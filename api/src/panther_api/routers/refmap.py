"""refmap's reference data: the organisms a `refmap` job maps for, with their names and gene
counts, and each organism's whole classification file, for one PANTHER release.

Each route takes the release as `?panther=`, refmap's default release without it. It's checked
against the engine's releases before anything else, and one refmap doesn't serve is a 404, as an
organism it doesn't map for is (openspec add-panther-20, design.md, decision 5).
"""

import functools
import gzip
import logging
import os
import time
from collections.abc import Iterator
from http import HTTPStatus
from typing import Annotated, BinaryIO

import panther_engine.refmap as engine
from fastapi import APIRouter, Header, HTTPException, Path, Query, Response, status
from fastapi.responses import StreamingResponse
from panther_engine.core.data import DataFolderError
from panther_engine.refmap import (
    classification_json_file,
    organism_codes,
    organism_genes,
    organism_names,
)
from pydantic import BaseModel, ConfigDict
from starlette.background import BackgroundTask

from panther_api.jobs.fields import LONGEST_SPECIES_CODE, SPECIES_CODE, schema_pattern
from panther_api.jobs.refmap import RefmapResult
from panther_api.jobs.release import release_names
from panther_api.problems import (
    NO_VALIDATION_PROBLEM,
    UNEXPECTED_DETAIL,
    Problem,
    problem_response,
)
from panther_api.routers.reference import list_json, list_response, list_responses

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/refmap", tags=["refmap"])


class RefmapOrganism(BaseModel):
    """An organism refmap maps for: its UniProt species code, such as `ENDPU`, which a `refmap`
    request's `organism` names; its name, such as `Endocarpon pusillum`; how many genes its
    classification file holds; and how many of them have a PANTHER ID.
    """

    model_config = ConfigDict(frozen=True)

    code: str
    name: str
    genes: int
    genes_with_panther_id: int


def organisms(panther: str) -> tuple[RefmapOrganism, ...]:
    """The organisms refmap maps for in release `panther`, from the engine, in its order. The
    request model checks `organism` against the same codes (jobs/refmap.py), so every listed code
    is accepted, and no other."""
    genes = organism_genes(panther)
    return tuple(
        RefmapOrganism(
            code=code,
            name=name,
            genes=genes[code].genes,
            genes_with_panther_id=genes[code].genes_with_panther_id,
        )
        for code, name in organism_names(panther).items()
    )


@functools.cache
def organisms_json(panther: str) -> bytes:
    """A release's organisms as the response's bytes, made once per release, not on every
    request: 1,533 entries for 19, about 110 KB (review of #64)."""
    return list_json(organisms(panther))


def _release_not_served() -> str:
    # Names the releases, never the requested value.
    return f"refmap doesn't serve that PANTHER release. It serves {release_names(engine.RELEASES)}."


def check_release(panther: str | None) -> str:
    """The release a request asked for, or refmap's default release without one. One refmap
    doesn't serve is a 404, before anything else is looked up or any path built."""
    if panther is None:
        return engine.DEFAULT_RELEASE
    if panther not in engine.RELEASES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=_release_not_served())
    return panther


def _release_description() -> str:
    return (
        f"The PANTHER release: {release_names(engine.RELEASES)}. Without it, refmap's default "
        f"release, {engine.DEFAULT_RELEASE}. A release refmap doesn't serve is a 404."
    )


# A plain string the route checks itself, so it can't fail validation: no 422.
Release = Annotated[str | None, Query(description=_release_description())]


# The response is the bytes made at import, so FastAPI documents the list but doesn't build it.
@router.get(
    "/organisms",
    summary="The organisms refmap maps for",
    response_model=list[RefmapOrganism],
    responses={
        **list_responses("organism"),
        status.HTTP_404_NOT_FOUND: {
            "model": Problem,
            "description": "refmap doesn't serve the PANTHER release asked for.",
        },
    },
    openapi_extra={NO_VALIDATION_PROBLEM: True},
)
async def refmap_organisms(panther: Release = None) -> Response:
    """Every organism a `refmap` job's `organism` may name in the PANTHER release, with its name
    and gene counts, in the engine's order.

    Needs no data folder. The response may be cached for an hour.
    """
    return list_response(organisms_json(check_release(panther)))


def organism_not_found(panther: str) -> str:
    """No form shows it, so it can name the list (unlike a job's organism message, review of
    #64)."""
    return (
        f"refmap doesn't map for an organism with that code in PANTHER {panther}. "
        f"GET /api/v1/refmap/organisms?panther={panther} lists every code it does."
    )


# What the file is sent in, read a piece at a time.
CHUNK = 64 * 1024
# A missing file is logged at most once in this long, as a job's unexpected error is
# (api/CLAUDE.md, "The log"), so repeated requests don't flood the log.
MISSING_LOG_SECONDS = 600.0


class _MissingLog:
    """Logs a missing classification JSON at most once in `MISSING_LOG_SECONDS`."""

    def __init__(self) -> None:
        self._last: float | None = None

    def error(self, message: str, *args: object) -> None:
        now = time.monotonic()
        if self._last is not None and now - self._last < MISSING_LOG_SECONDS:
            return
        self._last = now
        logger.error(message, *args)


_missing = _MissingLog()


def accepts_gzip(accept_encoding: str | None) -> bool:
    """Whether an `Accept-Encoding` header accepts gzip: `gzip` listed, without `q=0`."""
    for part in (accept_encoding or "").split(","):
        name, *params = (piece.strip() for piece in part.split(";"))
        if name.lower() == "gzip":
            return not any(
                param.replace(" ", "") in ("q=0", "q=0.0", "q=0.00", "q=0.000") for param in params
            )
    return False


def _chunks(stream: BinaryIO, size: int) -> Iterator[bytes]:
    """The file's first `size` bytes, its size when it was opened, so the body matches the
    `Content-Length` sent even if someone writes to the file in place meanwhile."""
    with stream:
        left = size
        while left > 0 and (chunk := stream.read(min(CHUNK, left))):
            left -= len(chunk)
            yield chunk


def _unsent(code: str, error: Exception) -> Response:
    """The generic 500 for a classification that can't be sent, its cause logged at most once
    in `MISSING_LOG_SECONDS`."""
    _missing.error("can't send the classification of %s: %s", code, error)
    failed = HTTPStatus.INTERNAL_SERVER_ERROR
    return problem_response(Problem(title=failed.phrase, status=failed, detail=UNEXPECTED_DETAIL))


def _gunzipped_chunks(stream: BinaryIO) -> Iterator[bytes]:
    with stream, gzip.GzipFile(fileobj=stream, mode="rb") as unzipped:
        while chunk := unzipped.read(CHUNK):
            yield chunk


@router.get(
    "/organisms/{code}/classification",
    summary="Every gene of an organism, with its PANTHER ID",
    response_model=RefmapResult,
    responses={
        status.HTTP_200_OK: {
            "description": "Every gene in the organism's classification file, one mapping per "
            "line, in the file's order, with its PANTHER ID, or null where the file says "
            "`NOHIT`. Sent gzipped (`Content-Encoding: gzip`) when the request accepts gzip.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": Problem,
            "description": "No organism refmap maps for in the PANTHER release has that code, "
            "or refmap doesn't serve the release.",
        },
    },
    # `code` and `panther` are plain strings and every bad value is a 404, so no 422 is possible.
    openapi_extra={NO_VALIDATION_PROBLEM: True},
)
async def refmap_classification(
    # The schema documents the shape; the route checks the code against the engine's list.
    code: Annotated[
        str,
        Path(
            description="The organism's UniProt species code, such as `ENDPU`.",
            json_schema_extra={
                "pattern": schema_pattern(SPECIES_CODE),
                "maxLength": LONGEST_SPECIES_CODE,
            },
        ),
    ],
    panther: Release = None,
    accept_encoding: Annotated[str | None, Header(include_in_schema=False)] = None,
) -> Response:
    """Every gene of the organism and its PANTHER ID, one mapping per line of its classification
    file, in the file's order, in the shape of a `refmap` job's result. For clients that need the
    whole organism rather than some IDs: the PANTHER website uses it as the reference list of a
    gene list analysis, where it read data.pantherdb.org's
    `generic_mapping/panther_classification/<long name>`.

    The response is built ahead of time (`panther-engine refmap data build-json`) and sent from
    disk as it is, a piece at a time: nothing is built or kept in memory, and no cache header or
    ETag is sent. The release, then the code, is checked against the engine's before any path is
    built from either. Without the built file, the request fails with the generic 500.
    """
    release = check_release(panther)
    if code not in organism_codes(release):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=organism_not_found(release))
    # Opened first, and its size taken from the open file: a copy replacing the file by renaming
    # it into place can't change what this response sends, or its length.
    try:
        stream: BinaryIO = classification_json_file(code, panther=release).open("rb")
    except (DataFolderError, OSError) as error:
        return _unsent(code, error)
    try:
        size = os.fstat(stream.fileno()).st_size
    except OSError as error:
        stream.close()
        return _unsent(code, error)
    headers = {"Vary": "Accept-Encoding"}
    if accepts_gzip(accept_encoding):
        headers |= {"Content-Encoding": "gzip", "Content-Length": str(size)}
        chunks = _chunks(stream, size)
    else:
        chunks = _gunzipped_chunks(stream)
    # The generators close the file when they finish; the background task closes it too if the
    # response ends before they start. That relies on the pinned uvicorn's ASGI spec 2.3: under
    # 2.4 or later, Starlette's StreamingResponse raises on a client disconnect and skips
    # `background`, and a generator that never started leaves the file to garbage collection.
    return StreamingResponse(
        chunks,
        media_type="application/json",
        headers=headers,
        background=BackgroundTask(stream.close),
    )
