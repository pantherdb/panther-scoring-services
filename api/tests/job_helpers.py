"""Job functions the tests run in worker processes, in place of `run_job`.

Workers are started with `spawn`: each imports these by name, so they must be module-level in a
module that isn't a test module. pytest puts tests/ on `sys.path`, and `multiprocessing` hands the
parent's `sys.path` to each worker. A monkeypatch in the test process never reaches a worker, so
a helper that needs a parameter reads an environment variable, which a worker inherits when it
starts.
"""

import os
import time
from pathlib import Path
from uuid import uuid4

import panther_engine.csnp
import panther_engine.hmmscore
import panther_engine.treegrafter
from panther_engine.core.data import MissingDataError
from panther_engine.core.errors import InputError

from panther_api.jobs.hmmscore import HmmscoreResult
from panther_api.jobs.tools import ToolsResult
from panther_api.jobs.treegrafter import TreegrafterResult
from panther_api.jobs.work import (
    CsnpJobRequest,
    HmmscoreJobRequest,
    JobOptions,
    JobRequest,
    JobResult,
    TreegrafterJobRequest,
    run_job,
)
from panther_api.settings import (
    HMMSCORE_MIN_TIME_LIMIT_SECONDS,
    HMMSCORE_TIME_LIMIT_SECONDS,
    TREEGRAFTER_MIN_TIME_LIMIT_SECONDS,
    TREEGRAFTER_TIME_LIMIT_SECONDS,
)
from panther_api.versions import ToolVersion

# The fake tool versions, as conftest's FAKE_REPORTS gives them.
FAKE_RESULT = ToolsResult(
    tools=[
        ToolVersion(name="blastp", version="2.17.0"),
        ToolVersion(name="hmmscan", version="3.4"),
        ToolVersion(name="hmmsearch", version="3.4"),
        ToolVersion(name="epa-ng", version="0.3.8"),
    ]
)

# The options the settings' defaults give (main.job_options), for a test that calls run_job.
DEFAULT_OPTIONS = JobOptions(
    hmmscore_cpu=0,
    hmmscore_time_limit_seconds=HMMSCORE_TIME_LIMIT_SECONDS,
    hmmscore_min_time_limit_seconds=HMMSCORE_MIN_TIME_LIMIT_SECONDS,
    treegrafter_time_limit_seconds=TREEGRAFTER_TIME_LIMIT_SECONDS,
    treegrafter_min_time_limit_seconds=TREEGRAFTER_MIN_TIME_LIMIT_SECONDS,
)

INTERNAL_PATH = "/data/panther/19/books/PTHR10000/hmmer.hmm"

# wait_for_gate() holds its job until a file at this path exists.
GATE_VARIABLE = "PANTHER_TEST_JOB_GATE"
GATE_TIMEOUT = 60.0


def report_fake_tools(_request: JobRequest, _options: JobOptions) -> ToolsResult:
    """What every test's workers run unless a test says otherwise: no real tools."""
    return FAKE_RESULT


def fail(_request: JobRequest, _options: JobOptions) -> ToolsResult:
    raise RuntimeError(f"failed reading {INTERNAL_PATH}")


def fail_differently(_request: JobRequest, _options: JobOptions) -> ToolsResult:
    """Fail as fail() does, with another message: another error to the log."""
    raise RuntimeError("another failure")


def fail_with_a_new_message(_request: JobRequest, _options: JobOptions) -> ToolsResult:
    """Fail from one place with a message that differs every time, as a time limit that scales
    with the input does: the same error to the log."""
    raise RuntimeError(f"ran past its time limit of {uuid4().hex} s")


def fail_elsewhere(_request: JobRequest, _options: JobOptions) -> ToolsResult:
    """Fail with fail()'s message, raised from another place: another error to the log."""
    raise RuntimeError(f"failed reading {INTERNAL_PATH}")


def exit_worker(_request: JobRequest, _options: JobOptions) -> ToolsResult:
    """End the worker process at once, as a crash would, past the pool's exception handling."""
    os._exit(1)


def wait_for_gate(_request: JobRequest, _options: JobOptions) -> ToolsResult:
    """Stay running until the test creates the gate file, then succeed."""
    gate = Path(os.environ[GATE_VARIABLE])
    deadline = time.monotonic() + GATE_TIMEOUT
    while not gate.exists():
        if time.monotonic() > deadline:
            raise TimeoutError("the test never opened the gate")
        time.sleep(0.02)
    return FAKE_RESULT


INPUT_ERROR_MESSAGE = "Unknown organism."


def raise_input_error(_request: JobRequest, _options: JobOptions) -> ToolsResult:
    """Report the input as unprocessable, as an engine service does: across the process boundary,
    so the test covers how the error is pickled as well as how the runner handles it."""
    raise InputError(INPUT_ERROR_MESSAGE)


def input_error_for_csnp(request: JobRequest, options: JobOptions) -> ToolsResult:
    """A `csnp` job raises the input error; any other job waits for the gate, then succeeds."""
    if isinstance(request, CsnpJobRequest):
        raise InputError(INPUT_ERROR_MESSAGE)
    return wait_for_gate(request, options)


# Each substitution's score from fake_score(): the fields after the token.
FAKE_FAMILY = "PTHR10366"
FAKE_AGE = 220
FAKE_MESSAGE = "possibly damaging"
FAKE_PDEL = "0.50"


def fake_score(
    request: panther_engine.csnp.CsnpInput, *, data_dir: Path | str | None = None
) -> panther_engine.csnp.CsnpResult:
    """The engine's `score()` without BLAST+ or data: the same score for each substitution, in
    order."""
    del data_dir
    return panther_engine.csnp.CsnpResult(
        FAKE_FAMILY,
        tuple(
            panther_engine.csnp.SubstitutionScore(token, FAKE_AGE, FAKE_MESSAGE, FAKE_PDEL)
            for token in request.substitutions
        ),
    )


# The hit from fake_hmmscore(). Its alignment names the options the search was given, so a test
# can see what reached the engine in the worker.
FAKE_PANTHER_ID = "PTHR18976:SF2"
FAKE_HMM_NAME = "APOLIPOPROTEIN E"
FAKE_EVALUE = "2.2e-133"
FAKE_SCORE = "439.0"
# The sequence fake_hmmscore() finds no hit for.
NO_HIT_SEQUENCE = "NOHITWHATSOEVER"


def fake_alignment(cpu: int, timeout: float | None) -> str:
    """fake_hmmscore()'s alignment for these options."""
    return f"cpu {cpu}, timeout {timeout}"


def fake_hmmscore(
    request: panther_engine.hmmscore.HmmscoreInput,
    *,
    data_dir: Path | str | None = None,
    cpu: int = 0,
    timeout: float | None = None,
) -> panther_engine.hmmscore.HmmscoreResult:
    """The engine's hmmscore `score()` without HMMER or data: the same hit for every sequence but
    NO_HIT_SEQUENCE, which has none."""
    del data_dir
    if request.sequence == NO_HIT_SEQUENCE:
        return panther_engine.hmmscore.HmmscoreResult(None)
    return panther_engine.hmmscore.HmmscoreResult(
        panther_engine.hmmscore.HmmHit(
            FAKE_PANTHER_ID, FAKE_HMM_NAME, FAKE_EVALUE, FAKE_SCORE, fake_alignment(cpu, timeout)
        )
    )


# The graft from fake_treegrafter(). Its score names the time limit the graft was given, so a test
# can see what reached the engine in the worker. Made-up values: no real family.
FAKE_GRAFT_ID = "PTHR00000:SF1"
FAKE_FAMILY_ALONE = "PTHR00000"
FAKE_ANNOTATIONS = "2026-08-28"
# The sequences fake_treegrafter() finds no hit for, and a family it can't place.
NO_GRAFT_SEQUENCE = "NOGRAFTWHATSOEVER"
FAMILY_ALONE_SEQUENCE = "FAMILYALONE"


def fake_graft_score(timeout: float | None) -> str:
    """fake_treegrafter()'s score for this time limit."""
    return f"timeout {timeout}"


def fake_treegrafter(
    request: panther_engine.treegrafter.TreegrafterInput,
    *,
    data_dir: Path | str | None = None,
    timeout: float | None = None,
) -> panther_engine.treegrafter.TreegrafterResult:
    """The engine's treegrafter `score()` without the tools or data: the same graft for every
    sequence but NO_GRAFT_SEQUENCE, which has none, and FAMILY_ALONE_SEQUENCE, a family it can't
    place."""
    del data_dir
    if request.sequence == NO_GRAFT_SEQUENCE:
        return panther_engine.treegrafter.TreegrafterResult(None, FAKE_ANNOTATIONS)
    alone = request.sequence == FAMILY_ALONE_SEQUENCE
    return panther_engine.treegrafter.TreegrafterResult(
        panther_engine.treegrafter.TreegrafterHit(
            panther_id=FAKE_FAMILY_ALONE if alone else FAKE_GRAFT_ID,
            node_id=None if alone else "AN1",
            graft_point=None if alone else "PTN000000001",
            go_terms=() if alone else ("GO:0000001", "GO:0000002"),
            protein_class=None if alone else "PC00000",
            score=fake_graft_score(timeout),
            evalue="5.7e-47",
            domain_score="170.1",
            domain_evalue="2.0e-46",
            hmm_from=1,
            hmm_to=300,
            ali_from=2,
            ali_to=301,
            env_from=1,
            env_to=305,
        ),
        FAKE_ANNOTATIONS,
    )


def score_with_a_fake_engine(request: JobRequest, options: JobOptions) -> JobResult:
    """The real `run_job`, in a worker, with the engine's cSNP, hmmscore and treegrafter `score()`
    replaced by fake_score(), fake_hmmscore() and fake_treegrafter(), and the options passed
    on."""
    panther_engine.csnp.score = fake_score
    panther_engine.hmmscore.score = fake_hmmscore
    panther_engine.treegrafter.score = fake_treegrafter
    return run_job(request, options)


# hmmscore jobs, with stand-ins for the work.

NO_HIT = HmmscoreResult(hit=None)

# The sequence of an hmmscore job that hold_hmmscore_jobs() fails, once its gate opens.
FAILING_SEQUENCE = "FAILTHISIMAGINARYPROTEIN"


def no_hmm_hit(request: JobRequest, _options: JobOptions) -> JobResult:
    """An hmmscore job finds no hit; any other job reports the fake tools."""
    return NO_HIT if isinstance(request, HmmscoreJobRequest) else FAKE_RESULT


# The sequences fail_hmmscore_jobs() fails, each as the engine can, and the message of each. A
# sequence that starts with PAST_THE_TIME_LIMIT runs past its time limit.
PAST_THE_TIME_LIMIT = "PASTTHETIMELIMIT"
TOOL_FAILS = "THETOOLFAILS"
UNEXPECTED_VALUE = "UNEXPECTEDVALUE"
TOOL_FAILURE_MESSAGE = f"hmmscan exited with status 1: can't open {INTERNAL_PATH}"
VALUE_ERROR_MESSAGE = f"the sequence must hold a letter: {INTERNAL_PATH}"


def fail_hmmscore_jobs(request: JobRequest, _options: JobOptions) -> JobResult:
    """An hmmscore job raises what the engine raises past its time limit, for a tool that fails
    or for a sequence it never gets, by its sequence, across the process boundary; any other finds
    no hit. Any other service's job reports the fake tools."""
    if not isinstance(request, HmmscoreJobRequest):
        return FAKE_RESULT
    sequence = request.input.sequence
    # A prefix, so a test can give the job the length it needs.
    if sequence.startswith(PAST_THE_TIME_LIMIT):
        raise panther_engine.hmmscore.TimeLimitError(
            "The search took longer than this service allows. Try a shorter sequence."
        )
    if sequence == TOOL_FAILS:
        raise panther_engine.hmmscore.HmmscoreError(TOOL_FAILURE_MESSAGE)
    if sequence == UNEXPECTED_VALUE:
        raise ValueError(VALUE_ERROR_MESSAGE)
    return NO_HIT


GRAFT_TOOL_FAILURE_MESSAGE = f"epa-ng exited with status 1: can't open {INTERNAL_PATH}"
MISSING_DATA_MESSAGE = f"the treegrafter data folder {INTERNAL_PATH} lacks famhmm/binHmm"
MISSING_DATA = "THEDATAISMISSING"
NO_GRAFT = TreegrafterResult(hit=None, annotations=FAKE_ANNOTATIONS)


def fail_treegrafter_jobs(request: JobRequest, _options: JobOptions) -> JobResult:
    """A treegrafter job raises what the engine raises past its time limit, for a tool that
    fails or without its data, by its sequence, across the process boundary; any other finds no
    hit. Any other service's job reports the fake tools."""
    if not isinstance(request, TreegrafterJobRequest):
        return FAKE_RESULT
    sequence = request.input.sequence
    # A prefix, so a test can give the job the length it needs.
    if sequence.startswith(PAST_THE_TIME_LIMIT):
        raise panther_engine.treegrafter.TimeLimitError(
            "The graft took longer than this service allows. Try a shorter sequence."
        )
    if sequence == TOOL_FAILS:
        raise panther_engine.treegrafter.TreegrafterError(GRAFT_TOOL_FAILURE_MESSAGE)
    if sequence == MISSING_DATA:
        raise MissingDataError(MISSING_DATA_MESSAGE)
    return NO_GRAFT


def hold_library_jobs(request: JobRequest, options: JobOptions) -> JobResult:
    """An hmmscore or treegrafter job stays running until the gate opens, then finds no hit, or
    fails if its sequence is FAILING_SEQUENCE. Any other job succeeds at once."""
    if not isinstance(request, HmmscoreJobRequest | TreegrafterJobRequest):
        return FAKE_RESULT
    wait_for_gate(request, options)
    if request.input.sequence == FAILING_SEQUENCE:
        raise RuntimeError("the job failed")
    return NO_HIT if isinstance(request, HmmscoreJobRequest) else NO_GRAFT


def hold_hmmscore_jobs(request: JobRequest, options: JobOptions) -> JobResult:
    """An hmmscore job stays running until the gate opens, then finds no hit, or fails if its
    sequence is FAILING_SEQUENCE. Any other job succeeds at once."""
    if not isinstance(request, HmmscoreJobRequest):
        return FAKE_RESULT
    wait_for_gate(request, options)
    if request.input.sequence == FAILING_SEQUENCE:
        raise RuntimeError("the hmmscore job failed")
    return NO_HIT
