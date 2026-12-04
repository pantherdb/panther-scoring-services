"""The job as the API returns it. Workers never import this module.

A scoring service joins by adding its own job model to `Job`: a `JobFields` with its `service`
and `result`.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, TypeAdapter

from panther_api.jobs.csnp import CsnpResult
from panther_api.jobs.hmmscore import HmmscoreResult
from panther_api.jobs.refmap import RefmapResult
from panther_api.jobs.tools import ToolsResult
from panther_api.jobs.treegrafter import TreegrafterResult
from panther_api.problems import Problem
from panther_api.versions import Versions


class JobStatus(StrEnum):
    """Where a job is. It only moves forward: queued, running, then succeeded or failed."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class JobFields[ServiceT: str, ResultT: BaseModel](BaseModel):
    """The fields every job has, in this order. Each job model sets `service` and `result`.

    Not itself in the schema: only the job models are.
    """

    id: UUID
    service: ServiceT
    status: JobStatus
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    result: ResultT | None
    error: Problem | None
    versions: Versions


class ToolsJob(JobFields[Literal["tools"], ToolsResult]):
    """A `tools` job. Times are UTC, and null until reached.

    `result` is null unless the job succeeded, and `error` is null unless it failed. `versions`
    are the API, engine and tool versions the job ran with.
    """


class CsnpJob(JobFields[Literal["csnp"], CsnpResult]):
    """A `csnp` job, with the same fields as every job. `result` is its PANTHER-PSEP scores.

    It fails with a 422 `error` when the engine can't read the sequence, and with the generic 500
    otherwise.
    """


class RefmapJob(JobFields[Literal["refmap"], RefmapResult]):
    """A `refmap` job, with the same fields as every job. `result` is the organism the IDs were
    mapped against, and one mapping per ID, in the order submitted.

    It fails with the generic 500 when the organism's data is missing.
    """


class HmmscoreJob(JobFields[Literal["hmmscore"], HmmscoreResult]):
    """An `hmmscore` job, with the same fields as every job. `result` is the best-scoring
    PANTHER HMM, or a null `hit`.

    Its search has a time limit that grows with the sequence's length. Past it, the job fails with
    a 503 `error`: the server may be busy, so try again later, or with a shorter sequence. It fails
    with the generic 500 when the HMM library is missing or a search tool fails.
    """


class TreegrafterJob(JobFields[Literal["treegrafter"], TreegrafterResult]):
    """A `treegrafter` job, with the same fields as every job. `result` is the best family's
    graft, or a null `hit`, and the date of the PAINT annotation release the graft read.

    Its graft has a time limit that grows with the sequence's length. Past it, the job fails with
    a 503 `error`: the server may be busy, so try again later, or with a shorter sequence. It fails
    with the generic 500 when the treegrafter data is missing or a grafting tool fails.
    """


# Tagged by `service`, like the request, so the frontend narrows the result the same way.
Job = Annotated[
    ToolsJob | CsnpJob | RefmapJob | HmmscoreJob | TreegrafterJob, Field(discriminator="service")
]

JOB_ADAPTER: TypeAdapter[Job] = TypeAdapter(Job)
