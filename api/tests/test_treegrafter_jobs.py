"""treegrafter jobs through the API, with stand-ins for the engine's graft (openspec
add-treegrafter-job; scoring-jobs: the treegrafter requirements, and the cap the two HMM library
services share). The real grafts are in test_treegrafter_scoring.py."""

import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any, cast

import panther_engine.treegrafter as engine_treegrafter
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from job_helpers import (
    DEFAULT_OPTIONS,
    FAILING_SEQUENCE,
    FAKE_ANNOTATIONS,
    FAKE_FAMILY_ALONE,
    FAKE_GRAFT_ID,
    FAKE_PANTHER_ID,
    FAMILY_ALONE_SEQUENCE,
    GRAFT_TOOL_FAILURE_MESSAGE,
    INTERNAL_PATH,
    MISSING_DATA,
    MISSING_DATA_MESSAGE,
    NO_GRAFT_SEQUENCE,
    PAST_THE_TIME_LIMIT,
    TOOL_FAILS,
    fail_treegrafter_jobs,
    fake_graft_score,
    fake_treegrafter,
    hold_library_jobs,
    score_with_a_fake_engine,
)
from polling import poll
from runner_helpers import run_with_a_runner, stays_queued, until

from panther_api.jobs.hmmscore import HmmscoreInput
from panther_api.jobs.models import JobStatus
from panther_api.jobs.runner import (
    TIME_LIMIT_DETAILS,
    UNEXPECTED_JOB_DETAIL,
    JobRunner,
    QueueFullError,
)
from panther_api.jobs.tools import ToolsInput
from panther_api.jobs.treegrafter import TreegrafterInput, TreegrafterResult
from panther_api.jobs.work import (
    HmmscoreJobRequest,
    Service,
    ToolsJobRequest,
    TreegrafterJobRequest,
    hmmscore_time_limit,
    run_job,
    time_limit,
    treegrafter_time_limit,
)
from panther_api.main import create_app, job_options
from panther_api.settings import Settings
from panther_api.versions import read_versions

PROBLEM = "application/problem+json"
SEQUENCE = "MKVLWAALLVTFLAGCQAKV"
LOC: list[str | int] = ["body", "treegrafter", "input", "sequence"]
# APOE's length, in residues: the form's example.
APOE_RESIDUES = 317

Job = dict[str, Any]


def treegrafter_job(sequence: object = SEQUENCE, **changes: object) -> dict[str, object]:
    return {"service": "treegrafter", "input": {"sequence": sequence, **changes}}


def submit(client: TestClient, body: object) -> Job:
    response = client.post("/api/v1/jobs", json=body)
    assert response.status_code == 202, response.text
    return response.json()


def finished(client: TestClient, body: object) -> Job:
    return poll(client, submit(client, body)["id"])[-1]


def runner(client: TestClient) -> JobRunner:
    return cast(FastAPI, client.app).state.jobs


# The request (scoring-jobs: treegrafter job request; treegrafter residue limit). The work is
# fail_treegrafter_jobs(), which finds no hit for an ordinary sequence.


@pytest.fixture
def no_graft_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr("panther_api.jobs.runner.run_job", fail_treegrafter_jobs)
    with TestClient(create_app()) as client:
        yield client


def assert_accepted(client: TestClient, body: object) -> None:
    """Valid: a 202 and a `treegrafter` job, polled at `Location`."""
    response = client.post("/api/v1/jobs", json=body)

    assert response.status_code == 202, response.text
    job = response.json()
    assert job["service"] == "treegrafter"
    assert response.headers["location"] == f"/api/v1/jobs/{job['id']}"
    assert len(runner(client).store) == 1


def assert_rejected(client: TestClient, body: object, locs: list[list[str | int]]) -> None:
    """A 422 validation problem at exactly `locs`, without `xyzzy`, and no job stored."""
    response = client.post("/api/v1/jobs", json=body)

    assert response.status_code == 422
    assert response.headers["content-type"] == PROBLEM
    assert sorted(str(error["loc"]) for error in response.json()["errors"]) == sorted(
        str(loc) for loc in locs
    )
    assert "xyzzy" not in response.text.lower()
    assert len(runner(client).store) == 0


def assert_over_the_residue_limit(client: TestClient, sequence: str, limit: str) -> None:
    """A 422 on `sequence` naming the limit, without the sequence, and no job stored."""
    response = client.post("/api/v1/jobs", json=treegrafter_job(sequence))

    assert response.status_code == 422
    assert response.headers["content-type"] == PROBLEM
    [error] = response.json()["errors"]
    assert error["loc"] == LOC
    assert error["msg"] == f"The sequence has more than {limit} residues."
    assert "WWWWWWWWWW" not in response.text
    assert len(runner(client).store) == 0


def test_a_valid_treegrafter_request_is_a_202_and_a_job(no_graft_client: TestClient) -> None:
    assert_accepted(no_graft_client, treegrafter_job())


def test_a_fasta_treegrafter_request_with_a_final_stop_is_accepted(
    no_graft_client: TestClient,
) -> None:
    assert_accepted(
        no_graft_client, treegrafter_job(">sp|P02649|APOE_HUMAN\nmkvlwaallv\ntflagcqakv*\n")
    )


def test_dots_underscores_and_inner_stops_are_accepted(no_graft_client: TestClient) -> None:
    assert_accepted(no_graft_client, treegrafter_job("MKV.LW_AALL*VT"))


def test_two_treegrafter_sequences_are_a_422_without_the_residues(client: TestClient) -> None:
    response = client.post("/api/v1/jobs", json=treegrafter_job(">one\nMKVQWERTY\n>two\nMKV"))

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["errors"]] == [LOC]
    assert "MKVQWERTY" not in response.text
    assert len(runner(client).store) == 0


@pytest.mark.parametrize(
    "sequence",
    [">xyzzy\nMKV1XYZZY", "MKV-XYZZY", "MKV~XYZZY", "MKV+XYZZY", "*", "", 12345],
    ids=["digit", "dash", "tilde", "plus", "no letters", "empty", "not a string"],
)
def test_each_invalid_treegrafter_sequence_is_a_422_without_the_value(
    client: TestClient, sequence: object
) -> None:
    assert_rejected(client, treegrafter_job(sequence), [LOC])


def test_no_treegrafter_sequence_is_a_422(client: TestClient) -> None:
    assert_rejected(client, {"service": "treegrafter", "input": {}}, [LOC])


def test_a_field_the_treegrafter_input_doesnt_take_is_a_422(client: TestClient) -> None:
    assert_rejected(
        client, treegrafter_job(species="HUMAN"), [["body", "treegrafter", "input", "species"]]
    )


def test_the_default_treegrafter_residue_limit_takes_10000(no_graft_client: TestClient) -> None:
    assert_accepted(no_graft_client, treegrafter_job("W" * 10_000))


def test_a_final_stop_isnt_counted_toward_the_treegrafter_limit(
    no_graft_client: TestClient,
) -> None:
    assert_accepted(no_graft_client, treegrafter_job("W" * 10_000 + "*"))


def test_past_the_default_treegrafter_residue_limit_is_a_422_naming_it(
    client: TestClient,
) -> None:
    assert_over_the_residue_limit(client, "W" * 10_001, "10,000")


def test_dots_underscores_and_inner_stops_count_toward_the_treegrafter_limit(
    client: TestClient,
) -> None:
    assert_over_the_residue_limit(client, "W" * 9_998 + ".*_", "10,000")


def test_a_lower_treegrafter_residue_limit_the_server_sets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PANTHER_API_TREEGRAFTER_MAX_RESIDUES", "5000")
    monkeypatch.setattr("panther_api.jobs.runner.run_job", fail_treegrafter_jobs)
    with TestClient(create_app()) as client:
        assert_over_the_residue_limit(client, "W" * 5_001, "5,000")
        assert_accepted(client, treegrafter_job("W" * 5_000))


def test_the_treegrafter_limit_leaves_hmmscores_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PANTHER_API_TREEGRAFTER_MAX_RESIDUES", "5000")
    monkeypatch.setattr("panther_api.jobs.runner.run_job", fail_treegrafter_jobs)
    with TestClient(create_app()) as client:
        body = {"service": "hmmscore", "input": {"sequence": "W" * 5_001}}
        response = client.post("/api/v1/jobs", json=body)

        assert response.status_code == 202, response.text


# The job, with the engine's `score()` replaced in the worker (job_helpers.fake_treegrafter),
# whose score names the time limit the graft was given (scoring-jobs: treegrafter job grafts with
# the engine; treegrafter job time limit; Job shape).


@pytest.fixture
def fake_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("panther_api.jobs.runner.run_job", score_with_a_fake_engine)


def fake_hit(timeout: int) -> dict[str, object]:
    return {
        "panther_id": FAKE_GRAFT_ID,
        "node_id": "AN1",
        "graft_point": "PTN000000001",
        "go_terms": ["GO:0000001", "GO:0000002"],
        "protein_class": "PC00000",
        "score": fake_graft_score(timeout),
        "evalue": "5.7e-47",
        "domain_score": "170.1",
        "domain_evalue": "2.0e-46",
        "hmm_from": 1,
        "hmm_to": 300,
        "ali_from": 2,
        "ali_to": 301,
        "env_from": 1,
        "env_to": 305,
    }


@pytest.mark.usefixtures("fake_engine")
def test_a_treegrafter_job_succeeds_with_the_engines_graft(client: TestClient) -> None:
    job = finished(client, treegrafter_job())

    assert job["status"] == "succeeded"
    assert job["error"] is None
    # 20 residues, with the default settings: 300 + 420 * 20 / 10,000 = 300.84 s.
    assert job["result"] == {"hit": fake_hit(301), "annotations": FAKE_ANNOTATIONS}


@pytest.mark.usefixtures("fake_engine")
def test_a_family_the_graft_cant_place_keeps_the_family(client: TestClient) -> None:
    job = finished(client, treegrafter_job(FAMILY_ALONE_SEQUENCE))

    assert job["status"] == "succeeded"
    hit = job["result"]["hit"]
    assert hit["panther_id"] == FAKE_FAMILY_ALONE
    assert (hit["node_id"], hit["graft_point"], hit["protein_class"], hit["go_terms"]) == (
        None,
        None,
        None,
        [],
    )


@pytest.mark.usefixtures("fake_engine")
def test_a_treegrafter_job_without_a_hit_succeeds_with_a_null_hit(client: TestClient) -> None:
    job = finished(client, treegrafter_job(NO_GRAFT_SEQUENCE))

    assert job["status"] == "succeeded"
    assert job["result"] == {"hit": None, "annotations": FAKE_ANNOTATIONS}
    assert job["error"] is None


@pytest.mark.usefixtures("fake_engine")
def test_a_treegrafter_job_names_only_its_own_data(client: TestClient) -> None:
    job = finished(client, treegrafter_job())

    assert job["versions"] == {
        **client.get("/api/v1/versions").json(),
        "data": [{"service": "treegrafter", "panther": "19", "default": True}],
    }


@pytest.mark.usefixtures("fake_engine")
def test_hmmscore_jobs_still_run_beside_treegrafter(client: TestClient) -> None:
    graft = submit(client, treegrafter_job())
    search = submit(client, {"service": "hmmscore", "input": {"sequence": SEQUENCE}})

    graft, search = poll(client, graft["id"])[-1], poll(client, search["id"])[-1]

    assert (graft["status"], search["status"]) == ("succeeded", "succeeded")
    assert graft["result"]["hit"]["panther_id"] == FAKE_GRAFT_ID
    assert search["result"]["hit"]["panther_id"] == FAKE_PANTHER_ID
    assert FAKE_GRAFT_ID not in json.dumps(search)


def score_of(client: TestClient, sequence: str) -> str:
    """The fake graft's score, which names the time limit the graft was given."""
    job = finished(client, treegrafter_job(sequence))
    assert job["status"] == "succeeded", job
    return job["result"]["hit"]["score"]


@pytest.mark.usefixtures("fake_engine")
def test_the_treegrafter_settings_reach_the_graft(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PANTHER_API_TREEGRAFTER_TIME_LIMIT_SECONDS", "600")
    monkeypatch.setenv("PANTHER_API_TREEGRAFTER_MIN_TIME_LIMIT_SECONDS", "600")
    with TestClient(create_app()) as client:
        assert score_of(client, SEQUENCE) == fake_graft_score(600)


@pytest.mark.usefixtures("fake_engine")
@pytest.mark.parametrize(("residues", "seconds"), [(10_000, 720), (APOE_RESIDUES, 313)])
def test_the_default_treegrafter_settings_reach_the_graft(
    client: TestClient, residues: int, seconds: int
) -> None:
    assert score_of(client, "W" * residues) == fake_graft_score(seconds)


# The time limit by length (scoring-jobs: treegrafter time limit by length).


@pytest.mark.parametrize(
    ("residues", "seconds"),
    [(0, 300), (1, 300), (APOE_RESIDUES, 313), (5_000, 510), (10_000, 720)],
)
def test_the_treegrafter_time_limit_grows_with_the_length(residues: int, seconds: int) -> None:
    assert treegrafter_time_limit(residues, job_options(Settings())) == seconds


def test_hmmscores_time_limits_are_unchanged() -> None:
    options = job_options(Settings())

    assert [hmmscore_time_limit(residues, options) for residues in (1, 317, 10_000)] == [
        120,
        139,
        720,
    ]
    assert time_limit(APOE_RESIDUES, 120, 720) == 139


def test_a_lower_treegrafter_residue_limit_doesnt_change_its_time_limits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PANTHER_API_TREEGRAFTER_MAX_RESIDUES", "5000")
    options = job_options(Settings())

    assert [treegrafter_time_limit(residues, options) for residues in (317, 5_000)] == [313, 510]


def test_run_job_grafts_a_treegrafter_job_with_its_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("panther_engine.treegrafter.score", fake_treegrafter)
    request = treegrafter_request("W" * APOE_RESIDUES)
    options = replace(
        DEFAULT_OPTIONS,
        treegrafter_time_limit_seconds=600,
        treegrafter_min_time_limit_seconds=600,
    )

    scores: list[str] = []
    for result in (run_job(request, DEFAULT_OPTIONS), run_job(request, options)):
        assert isinstance(result, TreegrafterResult)
        assert result.hit is not None
        scores.append(result.hit.score)

    assert scores == [fake_graft_score(313), fake_graft_score(600)]


def test_run_job_passes_the_engines_time_limit_error_on(monkeypatch: pytest.MonkeyPatch) -> None:
    def score(
        _request: engine_treegrafter.TreegrafterInput, **_options: object
    ) -> engine_treegrafter.TreegrafterResult:
        raise engine_treegrafter.TimeLimitError("too long")

    monkeypatch.setattr("panther_engine.treegrafter.score", score)

    with pytest.raises(engine_treegrafter.TimeLimitError):
        run_job(treegrafter_request(), DEFAULT_OPTIONS)


# How a treegrafter job fails, with the engine's errors raised in the worker
# (job_helpers.fail_treegrafter_jobs). scoring-jobs: A treegrafter job past its time limit;
# treegrafter job grafts with the engine: A grafting tool fails, The treegrafter data isn't there.


@pytest.fixture
def failing_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("panther_api.jobs.runner.run_job", fail_treegrafter_jobs)


@pytest.mark.usefixtures("failing_engine")
def test_a_treegrafter_job_past_its_time_limit_fails_with_a_503(client: TestClient) -> None:
    failed = finished(client, treegrafter_job(PAST_THE_TIME_LIMIT))
    succeeded = finished(client, treegrafter_job())

    assert failed["status"] == "failed"
    assert failed["result"] is None
    assert failed["error"] == {
        "type": "about:blank",
        "title": "Service Unavailable",
        "status": 503,
        "detail": (
            "The graft took longer than this service allows. The server may be busy: try again "
            "later, or with a shorter sequence."
        ),
    }
    assert failed["error"]["detail"] == TIME_LIMIT_DETAILS["treegrafter"]
    # The API's text, not the engine's.
    assert "Try a shorter sequence" not in json.dumps(failed)
    assert succeeded["status"] == "succeeded"
    assert succeeded["result"] == {"hit": None, "annotations": FAKE_ANNOTATIONS}


def test_hmmscores_time_limit_detail_is_unchanged() -> None:
    assert TIME_LIMIT_DETAILS["hmmscore"] == (
        "The search took longer than this service allows. The server may be busy: try again "
        "later, or with a shorter sequence."
    )


@pytest.mark.usefixtures("failing_engine")
def test_a_tools_job_still_runs_beside_a_graft_past_its_limit(client: TestClient) -> None:
    failed = submit(client, treegrafter_job(PAST_THE_TIME_LIMIT))
    tools = submit(client, {"service": "tools", "input": {}})

    assert poll(client, failed["id"])[-1]["error"]["status"] == 503
    assert poll(client, tools["id"])[-1]["status"] == "succeeded"


@pytest.mark.usefixtures("failing_engine")
@pytest.mark.parametrize(
    ("sequence", "message"),
    [(TOOL_FAILS, GRAFT_TOOL_FAILURE_MESSAGE), (MISSING_DATA, MISSING_DATA_MESSAGE)],
    ids=["a tool fails", "no data"],
)
def test_a_treegrafter_job_that_fails_otherwise_gets_the_generic_500(
    client: TestClient, sequence: str, message: str
) -> None:
    failed = finished(client, treegrafter_job(sequence))
    succeeded = finished(client, treegrafter_job())

    assert failed["status"] == "failed"
    assert failed["result"] is None
    assert failed["error"]["status"] == 500
    assert failed["error"]["detail"] == UNEXPECTED_JOB_DETAIL
    # Neither the engine's message nor the path it names reaches the job.
    assert message not in json.dumps(failed)
    assert INTERNAL_PATH not in json.dumps(failed)
    assert succeeded["status"] == "succeeded"


# The running caps, on a JobRunner of its own (openspec add-treegrafter-job, design.md, decision 6):
# treegrafter's own, and the one it shares with hmmscore. hold_library_jobs() stands in for the
# work: an hmmscore or treegrafter job runs until the gate opens.

BOTH: frozenset[Service] = frozenset({"hmmscore", "treegrafter"})
ONE_EACH: dict[Service, int] = {"hmmscore": 1, "treegrafter": 1}


def treegrafter_request(sequence: str = SEQUENCE) -> TreegrafterJobRequest:
    return TreegrafterJobRequest(
        service="treegrafter", input=TreegrafterInput.model_validate({"sequence": sequence})
    )


def hmmscore_request(sequence: str = SEQUENCE) -> HmmscoreJobRequest:
    return HmmscoreJobRequest(
        service="hmmscore", input=HmmscoreInput.model_validate({"sequence": sequence})
    )


def tools_request() -> ToolsJobRequest:
    return ToolsJobRequest(service="tools", input=ToolsInput())


@pytest.fixture
def library_gate(gate: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """hmmscore and treegrafter jobs stay running until the gate opens; others succeed at once."""
    monkeypatch.setattr("panther_api.jobs.runner.run_job", hold_library_jobs)
    return gate


def test_a_second_treegrafter_job_waits_for_the_first(library_gate: Path) -> None:
    # A shared cap of 2, so only treegrafter's own cap holds the second.
    async def test(jobs: JobRunner) -> None:
        first = jobs.submit(treegrafter_request())
        await until(first, JobStatus.RUNNING)
        second = jobs.submit(treegrafter_request())

        await stays_queued(second)

        library_gate.touch()
        await until(second, JobStatus.SUCCEEDED, JobStatus.FAILED)

        assert (first.status, second.status) == (JobStatus.SUCCEEDED, JobStatus.SUCCEEDED)
        assert first.finished_at is not None
        assert second.started_at is not None
        assert second.started_at >= first.finished_at

    run_with_a_runner(library_gate, test, max_running=ONE_EACH, shared_running=(BOTH, 2))


def test_hmmscore_runs_beside_a_waiting_treegrafter_job(library_gate: Path) -> None:
    async def test(jobs: JobRunner) -> None:
        running = jobs.submit(treegrafter_request())
        await until(running, JobStatus.RUNNING)
        waiting = jobs.submit(treegrafter_request())
        await stays_queued(waiting)

        search = jobs.submit(hmmscore_request())
        await until(search, JobStatus.RUNNING)

        assert waiting.status == JobStatus.QUEUED
        assert running.status == JobStatus.RUNNING

    run_with_a_runner(library_gate, test, workers=3, max_running=ONE_EACH, shared_running=(BOTH, 2))


def test_treegrafter_jobs_waiting_for_the_cap_fill_the_queue(library_gate: Path) -> None:
    async def test(jobs: JobRunner) -> None:
        accepted = [jobs.submit(treegrafter_request()) for _ in range(4)]

        with pytest.raises(QueueFullError):
            jobs.submit(treegrafter_request())

        assert len(jobs.store) == 4
        await until(accepted[0], JobStatus.RUNNING)
        for job in accepted[1:]:
            assert job.status == JobStatus.QUEUED

    run_with_a_runner(
        library_gate, test, max_queued=3, max_running=ONE_EACH, shared_running=(BOTH, 1)
    )


def test_a_failed_treegrafter_job_frees_its_place(library_gate: Path) -> None:
    async def test(jobs: JobRunner) -> None:
        failing = jobs.submit(treegrafter_request(FAILING_SEQUENCE))
        await until(failing, JobStatus.RUNNING)
        waiting = jobs.submit(treegrafter_request())
        await stays_queued(waiting)

        library_gate.touch()
        await until(waiting, JobStatus.SUCCEEDED, JobStatus.FAILED)

        assert failing.status == JobStatus.FAILED
        assert waiting.status == JobStatus.SUCCEEDED

    run_with_a_runner(library_gate, test, max_running=ONE_EACH, shared_running=(BOTH, 1))


def test_a_graft_waits_behind_an_hmmscore_job(library_gate: Path) -> None:
    async def test(jobs: JobRunner) -> None:
        search = jobs.submit(hmmscore_request())
        await until(search, JobStatus.RUNNING)
        graft = jobs.submit(treegrafter_request())

        # A worker is free, and treegrafter's own cap has room, but the shared one doesn't.
        await stays_queued(graft)

        library_gate.touch()
        await until(graft, JobStatus.SUCCEEDED, JobStatus.FAILED)

        assert (search.status, graft.status) == (JobStatus.SUCCEEDED, JobStatus.SUCCEEDED)
        assert search.finished_at is not None
        assert graft.started_at is not None
        assert graft.started_at >= search.finished_at

    run_with_a_runner(library_gate, test, max_running=ONE_EACH, shared_running=(BOTH, 1))


def test_an_hmmscore_job_waits_behind_a_graft(library_gate: Path) -> None:
    async def test(jobs: JobRunner) -> None:
        graft = jobs.submit(treegrafter_request())
        await until(graft, JobStatus.RUNNING)
        search = jobs.submit(hmmscore_request())

        await stays_queued(search)

        library_gate.touch()
        await until(search, JobStatus.SUCCEEDED, JobStatus.FAILED)

        assert search.status == JobStatus.SUCCEEDED

    run_with_a_runner(library_gate, test, max_running=ONE_EACH, shared_running=(BOTH, 1))


def test_another_service_runs_beside_the_shared_cap(library_gate: Path) -> None:
    async def test(jobs: JobRunner) -> None:
        search = jobs.submit(hmmscore_request())
        await until(search, JobStatus.RUNNING)
        graft = jobs.submit(treegrafter_request())
        await stays_queued(graft)

        tools = jobs.submit(tools_request())
        await until(tools, JobStatus.SUCCEEDED, JobStatus.FAILED)

        # The waiting graft held no worker, so the tools job had the free one.
        assert tools.status == JobStatus.SUCCEEDED
        assert graft.status == JobStatus.QUEUED
        assert search.status == JobStatus.RUNNING

    run_with_a_runner(library_gate, test, max_running=ONE_EACH, shared_running=(BOTH, 1))


def test_a_shared_cap_of_two_runs_a_graft_beside_an_hmmscore_job(library_gate: Path) -> None:
    async def test(jobs: JobRunner) -> None:
        search = jobs.submit(hmmscore_request())
        await until(search, JobStatus.RUNNING)
        graft = jobs.submit(treegrafter_request())

        await until(graft, JobStatus.RUNNING)

        assert search.status == JobStatus.RUNNING

    run_with_a_runner(library_gate, test, workers=3, max_running=ONE_EACH, shared_running=(BOTH, 2))


def test_jobs_waiting_for_the_shared_cap_fill_the_queue(library_gate: Path) -> None:
    async def test(jobs: JobRunner) -> None:
        search = jobs.submit(hmmscore_request())
        grafts = [jobs.submit(treegrafter_request()) for _ in range(2)]

        with pytest.raises(QueueFullError):
            jobs.submit(hmmscore_request())

        assert len(jobs.store) == 3
        await until(search, JobStatus.RUNNING)
        assert [graft.status for graft in grafts] == [JobStatus.QUEUED] * 2

    run_with_a_runner(
        library_gate, test, max_queued=2, max_running=ONE_EACH, shared_running=(BOTH, 1)
    )


def test_a_failed_job_frees_the_shared_place(library_gate: Path) -> None:
    async def test(jobs: JobRunner) -> None:
        failing = jobs.submit(hmmscore_request(FAILING_SEQUENCE))
        await until(failing, JobStatus.RUNNING)
        graft = jobs.submit(treegrafter_request())
        await stays_queued(graft)

        library_gate.touch()
        await until(graft, JobStatus.SUCCEEDED, JobStatus.FAILED)

        assert failing.status == JobStatus.FAILED
        assert graft.status == JobStatus.SUCCEEDED

    run_with_a_runner(library_gate, test, max_running=ONE_EACH, shared_running=(BOTH, 1))


def a_runner(shared_running: tuple[frozenset[Service], int]) -> JobRunner:
    return JobRunner(
        workers=2,
        max_queued=50,
        expiry=timedelta(hours=1),
        results_budget=1024 * 1024,
        versions=read_versions(),
        options=DEFAULT_OPTIONS,
        max_running=ONE_EACH,
        shared_running=shared_running,
    )


def test_a_shared_cap_on_a_service_that_doesnt_exist_is_refused() -> None:
    group = cast(frozenset[Service], frozenset({"hmmscore", "treegrafte"}))

    with pytest.raises(ValueError, match="treegrafte"):
        a_runner((group, 1))


def test_a_shared_cap_below_one_is_refused() -> None:
    with pytest.raises(ValueError, match="below 1"):
        a_runner((BOTH, 0))
