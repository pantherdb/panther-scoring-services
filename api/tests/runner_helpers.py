"""Running a JobRunner of its own, on a loop of its own, for the running caps' tests. The work is
a stand-in from job_helpers.py, held by the `gate` fixture's file."""

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from datetime import timedelta
from pathlib import Path

from job_helpers import DEFAULT_OPTIONS

from panther_api.jobs.models import JobStatus
from panther_api.jobs.runner import JobRunner
from panther_api.jobs.store import JobRecord
from panther_api.jobs.work import Service
from panther_api.versions import read_versions

HOLD_TIMEOUT = 60.0


async def until(job: JobRecord, *statuses: JobStatus) -> None:
    """Wait on the loop until the job's status is one of `statuses`."""
    deadline = time.monotonic() + HOLD_TIMEOUT
    while job.status not in statuses:
        assert time.monotonic() < deadline, f"job still {job.status}"
        await asyncio.sleep(0.02)


async def stays_queued(job: JobRecord) -> None:
    """The job is still queued however long the loop turns."""
    for _ in range(10):
        assert job.status == JobStatus.QUEUED
        await asyncio.sleep(0.05)


def run_with_a_runner(
    gate: Path,
    test: Callable[[JobRunner], Awaitable[None]],
    *,
    workers: int = 2,
    max_queued: int = 50,
    max_running: Mapping[Service, int],
    shared_running: tuple[frozenset[Service], int] | None = None,
) -> None:
    """Run `test` against a JobRunner with these workers and caps, on a loop of its own. The gate
    opens at the end, whatever happens."""

    async def main() -> None:
        jobs = JobRunner(
            workers=workers,
            max_queued=max_queued,
            expiry=timedelta(hours=1),
            results_budget=1024 * 1024,
            versions=read_versions(),
            options=DEFAULT_OPTIONS,
            max_running=max_running,
            shared_running=shared_running,
        )
        try:
            await test(jobs)
        finally:
            gate.touch()
            await jobs.close()

    asyncio.run(main())
