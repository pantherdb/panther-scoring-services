"""GET /api/v1/refmap/organisms/{code}/classification: every gene of an organism, with its
PANTHER ID, sent from the JSON the engine builds ahead of time (openspec api-service, refmap
organism classification).

The engine's tests check how the JSON is built from a classification file; these check that the
route sends it as it is, gzipped or not, and what it does without it."""

import gzip
import json
import logging
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from panther_engine.refmap import classification_json_file

from panther_api.main import create_app
from panther_api.routers import refmap
from panther_api.routers.refmap import accepts_gzip, organism_not_found

PATH = "/api/v1/refmap/organisms/{}/classification"
RESULT = {
    "organism": "ENDPU",
    "mappings": [
        {"id": "U1G4Q5", "panther_id": "PTHR10351"},
        {"id": "U1HV42", "panther_id": None},
        {"id": "U1G4Q5", "panther_id": "PTHR10351:SF2"},
    ],
}


@pytest.fixture
def data_client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[TestClient]:
    """An app whose data folder holds ENDPU's classification JSON only, in releases 19 and 20, so
    a request reads it whichever it names, or the default."""
    monkeypatch.setenv("PANTHER_DATA_DIR", str(tmp_path))
    for panther in ("19", "20"):
        path = classification_json_file("ENDPU", tmp_path, panther=panther)
        path.parent.mkdir(parents=True)
        path.write_bytes(gzip.compress(json.dumps(RESULT).encode(), mtime=0))
    monkeypatch.setattr(refmap, "_missing", refmap._MissingLog())  # pyright: ignore[reportPrivateUsage]
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        yield client


class ReplacedOnOpen:
    """ENDPU's JSON file, replaced by a rename into place the moment the route opens it, as an
    rsync --delay-updates landing mid-request would."""

    def __init__(self, path: Path, replacement: bytes) -> None:
        self.path = path
        self.replacement = replacement

    def open(self, mode: str) -> object:
        stream = self.path.open(mode)
        incoming = self.path.with_name(".incoming")
        incoming.write_bytes(self.replacement)
        incoming.replace(self.path)
        return stream


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Windows refuses to rename over an open file, so this case can't happen there",
)
def test_a_file_replaced_after_opening_is_sent_as_it_was(
    data_client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Fails if the size is taken from the path, not the open file: the new file's is longer.
    path = classification_json_file("ENDPU", tmp_path)
    original = path.read_bytes()
    longer = gzip.compress(json.dumps(RESULT | {"organism": "REPLACED" * 100}).encode())

    def replaced_on_open(_code: str, **_kwargs: object) -> ReplacedOnOpen:
        return ReplacedOnOpen(path, longer)

    monkeypatch.setattr(refmap, "classification_json_file", replaced_on_open)

    response = data_client.get(PATH.format("ENDPU"), headers={"Accept-Encoding": "gzip"})

    assert response.headers["content-length"] == str(len(original))
    assert response.json() == RESULT


def test_the_body_stops_at_the_size_it_was_opened_with(tmp_path: Path) -> None:
    # A file written in place while it's sent can't make the body longer than Content-Length.
    path = tmp_path / "file"
    path.write_bytes(b"x" * 100_000)
    stream = path.open("rb")
    with path.open("ab") as appended:
        appended.write(b"y" * 50_000)

    sent = b"".join(refmap._chunks(stream, 100_000))  # pyright: ignore[reportPrivateUsage]

    assert sent == b"x" * 100_000
    assert stream.closed


def test_a_client_that_accepts_gzip_gets_the_file_as_it_is(
    data_client: TestClient, tmp_path: Path
) -> None:
    response = data_client.get(PATH.format("ENDPU"), headers={"Accept-Encoding": "gzip"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.headers["content-encoding"] == "gzip"
    stored = classification_json_file("ENDPU", tmp_path).stat().st_size
    assert response.headers["content-length"] == str(stored)
    assert response.json() == RESULT


def test_a_client_that_doesnt_accept_gzip_gets_plain_json(data_client: TestClient) -> None:
    response = data_client.get(PATH.format("ENDPU"), headers={"Accept-Encoding": "identity"})

    assert response.status_code == 200
    assert "content-encoding" not in response.headers
    assert response.json() == RESULT


def test_nothing_says_the_response_may_be_cached(data_client: TestClient) -> None:
    response = data_client.get(PATH.format("ENDPU"))

    assert "cache-control" not in response.headers
    assert "etag" not in response.headers
    assert "last-modified" not in response.headers
    assert response.headers["vary"] == "Accept-Encoding"


@pytest.mark.parametrize(
    ("header", "accepted"),
    [
        ("gzip", True),
        ("gzip, deflate, br", True),
        ("deflate, GZIP;q=0.5", True),
        ("gzip;q=0", False),
        ("gzip; q=0.000", False),
        ("identity", False),
        ("", False),
        (None, False),
    ],
)
def test_accept_encoding(header: str | None, accepted: bool) -> None:
    assert accepts_gzip(header) is accepted


# Each reaches the route, as its 404's detail shows: `..` and an encoded `/` would be routed
# elsewhere, to the router's own 404, so they wouldn't test the route's check.
@pytest.mark.parametrize("code", ["NOPE1", "endpu", "ENDPUX", "%2E%2E", "ENDP%20", "HUMAN"])
def test_a_code_refmap_doesnt_map_for_is_a_404_and_reads_nothing(
    data_client: TestClient, monkeypatch: pytest.MonkeyPatch, code: str
) -> None:
    def no_path(*_args: object, **_kwargs: object) -> Path:
        raise AssertionError("a path was built for an unlisted code")

    monkeypatch.setattr(refmap, "classification_json_file", no_path)
    response = data_client.get(PATH.format(code))

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["detail"] == organism_not_found("20")


def test_a_listed_organism_without_its_json_fails_with_the_generic_500_logged_once(
    data_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR, logger="panther_api.routers.refmap"):
        first = data_client.get(PATH.format("ABSGL"))
        second = data_client.get(PATH.format("ABSGL"))

    for response in (first, second):
        assert response.status_code == 500
        assert response.headers["content-type"] == "application/problem+json"
        assert "ABSGL" not in response.text
        assert "classification_json" not in response.text
    logged = [record for record in caplog.records if record.name == "panther_api.routers.refmap"]
    assert len(logged) == 1
    assert "ABSGL" in logged[0].getMessage()


def test_without_a_data_folder_it_fails_with_the_generic_500(
    data_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PANTHER_DATA_DIR")

    response = data_client.get(PATH.format("ENDPU"))

    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"


def test_the_route_is_in_the_schema_with_its_404_problem_and_no_422(
    data_client: TestClient,
) -> None:
    schema = data_client.get("/api/v1/openapi.json").json()
    entry = schema["paths"]["/api/v1/refmap/organisms/{code}/classification"]["get"]

    content = entry["responses"]["200"]["content"]["application/json"]["schema"]
    assert content == {"$ref": "#/components/schemas/RefmapResult"}
    not_found = entry["responses"]["404"]["content"]["application/problem+json"]["schema"]
    assert not_found == {"$ref": "#/components/schemas/Problem"}
    assert "422" not in entry["responses"]
    assert "x-no-validation-problem" not in entry


# The release (openspec add-panther-20: api-service, refmap routes take a PANTHER release).


def test_release_19_is_its_classification(data_client: TestClient) -> None:
    response = data_client.get(PATH.format("ENDPU"), params={"panther": "19"})

    assert response.status_code == 200
    assert response.json() == RESULT


# Each reaches the route's check, as its 404's detail shows. `..%2F19` is decoded to `../19`.
@pytest.mark.parametrize("panther", ["18", "21", "19.0", "PANTHER19", "..%2F19", "", "X9X9X"])
def test_a_release_refmap_doesnt_serve_is_a_404_and_reads_nothing(
    data_client: TestClient, monkeypatch: pytest.MonkeyPatch, panther: str
) -> None:
    def no_path(*_args: object, **_kwargs: object) -> Path:
        raise AssertionError("a path was built for a release refmap doesn't serve")

    monkeypatch.setattr(refmap, "classification_json_file", no_path)
    response = data_client.get(f"{PATH.format('ENDPU')}?panther={panther}")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    detail = response.json()["detail"]
    assert detail == "refmap doesn't serve that PANTHER release. It serves 19 or 20."
    if panther:
        assert panther not in detail.removesuffix("It serves 19 or 20.")
    assert "X9X9X" not in response.text


@pytest.fixture
def two_releases(monkeypatch: pytest.MonkeyPatch) -> None:
    """refmap serving made-up releases 19 and 20, with 20 the default; ENDPU only in 19."""
    codes = {"19": frozenset({"ENDPU", "ABSGL"}), "20": frozenset({"ABSGL"})}
    monkeypatch.setattr("panther_engine.refmap.RELEASES", ("19", "20"))
    monkeypatch.setattr("panther_engine.refmap.DEFAULT_RELEASE", "20")

    def organism_codes(panther: str) -> frozenset[str]:
        return codes[panther]

    monkeypatch.setattr(refmap, "organism_codes", organism_codes)


@pytest.mark.usefixtures("two_releases")
def test_an_organism_of_another_release(data_client: TestClient) -> None:
    named = data_client.get(PATH.format("ENDPU"), params={"panther": "19"})
    default = data_client.get(PATH.format("ENDPU"))

    assert named.status_code == 200
    assert named.json() == RESULT
    assert default.status_code == 404
    assert default.json()["detail"] == organism_not_found("20")
    assert "PANTHER 20" in default.json()["detail"]


@pytest.mark.usefixtures("two_releases")
def test_the_404_names_every_release(data_client: TestClient) -> None:
    response = data_client.get(PATH.format("ABSGL"), params={"panther": "18"})

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "refmap doesn't serve that PANTHER release. It serves 19 or 20."
    )


def test_the_release_is_in_the_routes_schema(data_client: TestClient) -> None:
    schema = data_client.get("/api/v1/openapi.json").json()
    entry = schema["paths"]["/api/v1/refmap/organisms/{code}/classification"]["get"]

    (parameter,) = [item for item in entry["parameters"] if item["name"] == "panther"]
    assert parameter["in"] == "query"
    assert parameter["required"] is False
    assert "19" in parameter["description"]
    assert "422" not in entry["responses"]
