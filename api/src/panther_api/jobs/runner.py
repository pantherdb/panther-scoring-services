"""Runs each job's work in a pool of worker processes, and keeps its state on the event loop.

Every change to a job happens in that job's asyncio task, on the event loop, so no lock is
needed: the pool's future completes on another thread, and `asyncio.wrap_future` hands the
outcome back to the loop.

Each job gets one line in the log when it finishes, and one at DEBUG when it's submitted. The lines
give the size of the input (`log_summary()`), never what was submitted.
"""

import asyncio
import logging
import multiprocessing
import re
from collections import Counter
from collections.abc import Mapping
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from http import HTTPStatus

from fastapi.concurrency import run_in_threadpool
from panther_engine.core.errors import InputError
from panther_engine.hmmscore import TimeLimitError as HmmscoreTimeLimitError
from panther_engine.treegrafter import TimeLimitError as TreegrafterTimeLimitError

from panther_api.jobs import store as job_store
from panther_api.jobs.store import JobRecord, JobStore
from panther_api.jobs.work import (
    SERVICES,
    HmmscoreJobRequest,
    JobOptions,
    JobRequest,
    Service,
    TreegrafterJobRequest,
    hmmscore_time_limit,
    run_job,
    treegrafter_time_limit,
)
from panther_api.problems import Problem
from panther_api.versions import Versions

logger = logging.getLogger(__name__)

UNEXPECTED_JOB_DETAIL = "The job hit an unexpected error and could not complete."
WORKER_STOPPED_DETAIL = "The worker running the job stopped unexpectedly."
TIME_LIMIT_DETAILS: Mapping[str, str] = {
    "hmmscore": (
        "The search took longer than this service allows. The server may be busy: try again "
        "later, or with a shorter sequence."
    ),
    "treegrafter": (
        "The graft took longer than this service allows. The server may be busy: try again "
        "later, or with a shorter sequence."
    ),
}
"""A job past its time limit, by service: a 503, since a short query gets there only on a busy
server, so the input isn't at fault (openspec wire-hmmscore, design.md, decision 3). The API's own
text, not the engine's. A graft's says "graft", since its slow step can be EPA-ng (openspec
add-treegrafter-job, design.md, decision 5)."""

TIME_LIMIT_ERRORS = (HmmscoreTimeLimitError, TreegrafterTimeLimitError)
"""The engine's time-limit errors, one per service with a time limit. They're separate classes."""

TRACEBACK_INTERVAL = timedelta(minutes=10)
"""An unexpected error's traceback is logged once in this time; repeats name that job instead."""

REFUSAL_INTERVAL = timedelta(minutes=1)
"""Refused submissions are logged at most once in this time; the next line counts them."""

INPUT_ERROR_OUTCOME = "failed 422, the engine couldn't process the input"
"""The line for a job that failed on its input. Not the engine's message: it's written for the
person who submitted the input, and may one day quote it."""

# A frame in a formatted traceback: `  File "/path/x.py", line 12, in name`.
_FRAME = re.compile(r'^\s*File "([^"]*)", line (\d+), in (\S+)', re.MULTILINE)


def _job_problem(detail: str, status: HTTPStatus = HTTPStatus.INTERNAL_SERVER_ERROR) -> Problem:
    return Problem(title=status.phrase, status=status, detail=detail)


class QueueFullError(Exception):
    """As many jobs are waiting, for a worker or for their service's running cap, as the waiting
    cap allows. No job was stored."""


def _seconds(start: datetime | None, end: datetime | None) -> float:
    return (end - start).total_seconds() if start is not None and end is not None else 0.0


def _raised_at(error: BaseException) -> str:
    """Where the error was raised: the innermost frame, `file:line in function`.

    An error from a worker comes back with the worker's traceback as text, chained as its cause
    by concurrent.futures, so its innermost frame is read from that text. Any other error, such as
    BrokenProcessPool, has its frames here.
    """
    cause = error.__cause__
    if cause is not None and (frames := _FRAME.findall(str(cause))):
        file, line, function = frames[-1]
        return f"{file}:{line} in {function}"
    frames_here = error.__traceback__
    if frames_here is None:
        return ""
    while frames_here.tb_next is not None:
        frames_here = frames_here.tb_next
    code = frames_here.tb_frame.f_code
    return f"{code.co_filename}:{frames_here.tb_lineno} in {code.co_name}"


def _describe(job: JobRecord) -> str:
    """`Job <id> csnp, HUMAN, 347 residues, 3 substitutions`, or `Job <id> tools`."""
    return f"Job {job.id} {job.service}" + (f", {job.summary}" if job.summary else "")


@dataclass
class _ErrorSeen:
    job_id: str
    first: datetime
    count: int = 1


class _RecentErrors:
    """The unexpected errors seen in the last TRACEBACK_INTERVAL, by type and where they were
    raised, so that a traceback is logged once while every job fails the same way (openspec
    add-api-logging, design.md, decision 7).

    Not by message: a message can vary from job to job, such as a time limit that scales with the
    input, and two bugs can share a generic one.

    The times are the jobs' own `finished_at`, so a test moves them with store.utcnow. A clock
    stepped back keeps an entry longer, so a repeat goes without its traceback a little longer.
    """

    def __init__(self) -> None:
        self._seen: dict[tuple[str, str], _ErrorSeen] = {}

    def repeat_of(self, error: BaseException, job_id: str, now: datetime) -> _ErrorSeen | None:
        """The earlier sighting this error repeats, counting this one, or None if it's new."""
        self._seen = {
            key: seen for key, seen in self._seen.items() if now - seen.first < TRACEBACK_INTERVAL
        }
        key = (type(error).__qualname__, _raised_at(error))
        seen = self._seen.get(key)
        if seen is None:
            self._seen[key] = _ErrorSeen(job_id, now)
            return None
        seen.count += 1
        return seen


class _Refusals:
    """Refused submissions, logged at most once in REFUSAL_INTERVAL, so a client retrying in a
    loop against a full queue can't fill the log. The first refusal after a quiet interval is
    logged at once; the ones in the interval after a line are counted, and the next line, once
    the interval has passed, gives the count since the previous line."""

    def __init__(self) -> None:
        self._last_line: datetime | None = None
        self._since_last_line = 0

    def refused(self, service: str, unfinished: int, max_queued: int) -> None:
        now = job_store.utcnow()
        self._since_last_line += 1
        if self._last_line is not None and now - self._last_line < REFUSAL_INTERVAL:
            return
        if self._last_line is None or self._since_last_line == 1:
            what = f"a {service} job"
        else:
            since = self._last_line.strftime("%Y-%m-%dT%H:%M:%SZ")
            what = f"{self._since_last_line} jobs since {since}, the last a {service} job"
        logger.warning(
            "Refused %s: the queue is full, with %d jobs running or waiting and a cap of %d "
            "waiting",
            what,
            unfinished,
            max_queued,
        )
        self._last_line = now
        self._since_last_line = 0


class JobRunner:
    """The job store, the worker pool, and a task per job that waits for its work."""

    def __init__(
        self,
        *,
        workers: int,
        max_queued: int,
        expiry: timedelta,
        results_budget: int,
        versions: Versions,
        options: JobOptions,
        max_running: Mapping[Service, int] | None = None,
        shared_running: tuple[frozenset[Service], int] | None = None,
    ) -> None:
        """`options` go to every job's work, beside its request: what it needs from the settings,
        which a worker never reads (openspec wire-hmmscore, design.md, decision 2).

        `max_running` caps the jobs of a service that may run at once, such as
        `{"hmmscore": 1}`; a service it doesn't name is capped only by the workers.

        `shared_running` caps the jobs of a group of services that may run at once, together,
        such as `(frozenset({"hmmscore", "treegrafter"}), 1)`, besides each one's own cap. A job of
        the group runs only when its own cap and the shared one both have room (openspec
        add-treegrafter-job, design.md, decision 6).

        Raises ValueError if `max_running` or `shared_running` names a service `JobRequest`
        doesn't have: a misspelled key would otherwise leave that service uncapped without a word.
        Also if a cap is below 1, which would leave those jobs queued for ever.
        """
        if unknown := sorted(set(max_running or {}) - SERVICES):
            raise ValueError(f"max_running names services that don't exist: {', '.join(unknown)}")
        if below := sorted(service for service, most in (max_running or {}).items() if most < 1):
            raise ValueError(f"max_running caps services below 1: {', '.join(below)}")
        shared_group, shared_most = shared_running or (frozenset[str](), 0)
        if unknown := sorted(shared_group - SERVICES):
            raise ValueError(
                f"shared_running names services that don't exist: {', '.join(unknown)}"
            )
        if shared_running is not None and shared_most < 1:
            raise ValueError(f"shared_running's cap is below 1: {shared_most}")
        self.store = JobStore(expiry, results_budget=results_budget)
        self._versions = versions
        self._options = options
        self._workers = workers
        self._max_queued = max_queued
        self._pool = self._new_pool()
        self._slots = asyncio.Semaphore(workers)
        self._max_running: dict[str, int] = {
            service: most for service, most in (max_running or {}).items()
        }
        # One per capped service (openspec add-hmmscore-job, design.md, decision 6).
        self._running_caps = {
            service: asyncio.Semaphore(most) for service, most in self._max_running.items()
        }
        self._shared_group: frozenset[str] = shared_group
        self._shared_most = shared_most
        self._shared_cap = asyncio.Semaphore(shared_most) if shared_running is not None else None
        self._tasks: set[asyncio.Task[None]] = set()
        # Jobs submitted and not yet finished, running or waiting, by service.
        self._unfinished: Counter[str] = Counter()
        self._errors = _RecentErrors()
        self._refusals = _Refusals()

    def _waiting(self, unfinished: Mapping[str, int]) -> int:
        """How many of these unfinished jobs wait, for a worker, for their service's cap or for
        the shared cap.

        A capped service's jobs hold its cap until they finish, so min(unfinished, cap) of them
        hold it, and the rest wait for it, holding nothing. Of the shared group's holders, at most
        the shared cap's number can also hold the shared place. Those, and every job outside the
        group, then take worker slots, so min(workers, what could run) run: a worker is idle only
        when no job is waiting for one. The rest wait. With no caps it's the jobs past one per
        worker, as before the caps.
        """
        grouped = others = 0
        for service, count in unfinished.items():
            could = min(count, self._max_running.get(service, count))
            if service in self._shared_group:
                grouped += could
            else:
                others += could
        if self._shared_cap is not None:
            grouped = min(grouped, self._shared_most)
        return sum(unfinished.values()) - min(self._workers, others + grouped)

    def submit(self, request: JobRequest) -> JobRecord:
        """Store a new job and start its task. Call it on the event loop.

        Raises QueueFullError, and stores nothing, when the job would have to wait, for a worker
        or for its service's cap, and `max_queued` jobs already are.
        """
        # Counted from the unfinished jobs, not by status, because a job becomes `running` only
        # when its task next gets the loop: jobs submitted back to back while a worker is free
        # would otherwise count as waiting. A new job that would run adds nothing to the waiting
        # count, so this refuses it only when it would wait and the waiting cap is full.
        unfinished = self._unfinished.copy()
        unfinished[request.service] += 1
        if self._waiting(unfinished) > self._max_queued:
            self._refusals.refused(request.service, self._unfinished.total(), self._max_queued)
            raise QueueFullError
        job = self.store.add(request, self._versions)
        self._unfinished[request.service] += 1
        task = asyncio.create_task(self._run(job, request))
        # The loop keeps only a weak reference to a task: keep it alive until it's done.
        self._tasks.add(task)
        task.add_done_callback(partial(self._finished, service=request.service))
        # Last, once the job is running, so a failure here can't leave it stored but never run.
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug("%s: submitted", _describe(job))
        return job

    def _finished(self, task: asyncio.Task[None], *, service: str) -> None:
        self._tasks.discard(task)
        self._unfinished[service] -= 1

    def _new_pool(self) -> ProcessPoolExecutor:
        # spawn on every platform (docs/design/tech-stack.md, API recommendation 1). Processes
        # start only when a job arrives.
        return ProcessPoolExecutor(
            max_workers=self._workers, mp_context=multiprocessing.get_context("spawn")
        )

    async def _run(self, job: JobRecord, request: JobRequest) -> None:
        # The pool gets at most one job per worker, so a job it has been given is running, not
        # waiting in the pool's own queue. The rest wait here, `queued`. A capped service's job
        # takes its service's place before a worker slot, so while it waits for the cap it holds
        # no worker, and another service's job runs on the free one.
        cap = self._running_caps.get(request.service, nullcontext())
        # Then the shared place, if the service is in the group: always in this order, its own cap
        # first, so no two jobs each hold what the other waits for (design.md of
        # add-treegrafter-job, decision 6).
        shared = (
            self._shared_cap
            if self._shared_cap is not None and request.service in self._shared_group
            else nullcontext()
        )
        async with cap, shared, self._slots:
            job.start()
            pool = self._pool
            try:
                # Looked up when called, so a test can patch `run_job` with a function of its own.
                result = await asyncio.wrap_future(pool.submit(run_job, request, self._options))
            except BrokenProcessPool as error:
                # A worker died. The pool fails every job it holds and takes no more, so replace
                # it; jobs still queued here then run on the new one.
                # The pool first, so a failure while logging can't leave it broken for every
                # later job.
                self.store.fail(job, _job_problem(WORKER_STOPPED_DETAIL))
                self._replace_pool(pool)
                self._log_unexpected(job, error, "failed 500, the worker stopped")
            except TIME_LIMIT_ERRORS:
                # Not a fault, and not the input's: the server was too busy, or the sequence too
                # long, for the limit. Logged as a fixed outcome with the limit, no traceback.
                detail = TIME_LIMIT_DETAILS[request.service]
                self.store.fail(job, _job_problem(detail, HTTPStatus.SERVICE_UNAVAILABLE))
                logger.warning("%s", self._finish_line(job, self._past_its_time_limit(request)))
            except InputError as error:
                # The user's input, not a fault: the engine writes the message for the user, with
                # no paths or tool output (engine-core, "Input errors"). Shown to the user as
                # given; logged as a fixed outcome without the message or a traceback.
                self.store.fail(job, _job_problem(str(error), HTTPStatus.UNPROCESSABLE_CONTENT))
                logger.info("%s", self._finish_line(job, INPUT_ERROR_OUTCOME))
            except Exception as error:
                # As for a 500 (problems.py), nothing about the exception goes in the job. The
                # log gets it, with the worker's traceback: concurrent.futures chains it as the
                # exception's cause.
                self.store.fail(job, _job_problem(UNEXPECTED_JOB_DETAIL))
                self._log_unexpected(job, error, "failed 500")
            else:
                self.store.succeed(job, result)
                logger.info("%s", self._finish_line(job, "succeeded"))

    def _past_its_time_limit(self, request: JobRequest) -> str:
        """The outcome of a job past its time limit, worked out as the work did, from the
        request and the options, so it needs nothing from the exception."""
        match request:
            case HmmscoreJobRequest():
                limit = hmmscore_time_limit(request.input.residues, self._options)
            case TreegrafterJobRequest():
                limit = treegrafter_time_limit(request.input.residues, self._options)
            case _:
                return "failed 503, past its time limit"
        return f"failed 503, past its time limit of {limit} s"

    @staticmethod
    def _finish_line(job: JobRecord, outcome: str) -> str:
        waited = _seconds(job.created_at, job.started_at)
        ran = _seconds(job.started_at, job.finished_at)
        return f"{_describe(job)}: {outcome}, waited {waited:.1f} s, ran {ran:.1f} s"

    def _log_unexpected(self, job: JobRecord, error: BaseException, outcome: str) -> None:
        """The finish line at ERROR, with the traceback unless the same error has had one in the
        last TRACEBACK_INTERVAL."""
        line = self._finish_line(job, outcome)
        # A failed job always has finished_at; created_at only satisfies the type.
        seen = self._errors.repeat_of(error, str(job.id), job.finished_at or job.created_at)
        if seen is None:
            logger.error("%s", line, exc_info=error)
            return
        since = seen.first.strftime("%Y-%m-%dT%H:%M:%SZ")
        logger.error(
            "%s (same error as job %s, seen %d times since %s)",
            line,
            seen.job_id,
            seen.count,
            since,
        )

    def _replace_pool(self, broken: ProcessPoolExecutor) -> None:
        # Every job that was in the broken pool gets here. Only the first replaces it: every task
        # runs on the event loop, so nothing can change `self._pool` between the check and the set.
        if self._pool is broken:
            self._pool = self._new_pool()
            broken.shutdown(wait=False, cancel_futures=True)

    async def close(self) -> None:
        """Cancel the jobs not yet running, and wait for the running ones to finish."""
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        await run_in_threadpool(self._pool.shutdown, wait=True, cancel_futures=True)
