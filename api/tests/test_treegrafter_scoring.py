"""`treegrafter` jobs end to end: the API, a real worker, the engine, `hmmsearch`, EPA-ng and the
engine's committed fixture of three families (scoring-jobs: treegrafter job grafts with the
engine).

Skipped without `hmmsearch` and EPA-ng at the image's versions, as natively on Windows and in CI's
`api` job; CI's `api-image` job runs them on both architectures. No `data` marker: the fixture is
in the repository, and a pytest fixture installs it in a temporary data folder through the
engine's `panther_engine.treegrafter.parity` (openspec add-treegrafter-job, design.md, decision
9). Each job's hit is compared with the engine's golden through `differences()`, which leaves out
the graft point, since EBI's row doesn't have it.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from markers import REPO_ROOT
from panther_engine.treegrafter import DEFAULT_RELEASE, TimeLimitError, TreegrafterHit
from panther_engine.treegrafter.parity import (
    data_folder,
    differences,
    expected_hit,
    read_cases,
    sequence_of,
)
from polling import poll

from panther_api.jobs.treegrafter import TreegrafterInput, run_treegrafter
from panther_api.jobs.work import run_job
from panther_api.main import create_app

pytestmark = pytest.mark.tools("hmmsearch", "epa-ng")

GOLDEN = REPO_ROOT / "engine" / "tests" / "golden" / "treegrafter"
RELEASE = "19"
"""The PANTHER release the goldens are from. Each job names it, so a change of the default release
changes no test but the defaults' (openspec add-panther-20, design.md, decision 10)."""
FIXTURE = REPO_ROOT / "engine" / "tests" / "fixtures" / "treegrafter"
# The goldens made on the fixture, the same on both architectures (#90).
RESULTS = GOLDEN / "parity" / "fixture"
# The fixture's annotation release.
ANNOTATIONS = "2026-08-28"
# A graft on the fixture takes seconds; the first job also starts a worker.
POLL_TIMEOUT = 300.0
CASES = {case.name for case in read_cases(GOLDEN)}


@pytest.fixture(scope="module")
def fixture_data() -> Iterator[Path]:
    """The engine's fixture, installed once for the module in a temporary data folder."""
    with data_folder("fixture", None, FIXTURE) as folder:
        yield folder


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, fixture_data: Path) -> Iterator[TestClient]:
    """An app whose workers run the real work on the fixture. The workers start with the first
    job, so they inherit `PANTHER_DATA_DIR` from here."""
    monkeypatch.setattr("panther_api.jobs.runner.run_job", run_job)
    monkeypatch.setenv("PANTHER_DATA_DIR", str(fixture_data))
    with TestClient(create_app()) as client:
        yield client


def run(client: TestClient, name: str) -> dict[str, Any]:
    assert name in CASES
    response = client.post(
        "/api/v1/jobs",
        json={
            "service": "treegrafter",
            "input": {"sequence": sequence_of(GOLDEN, name), "panther": RELEASE},
        },
    )
    assert response.status_code == 202, response.text
    job = poll(client, response.json()["id"], timeout=POLL_TIMEOUT, interval=0.2)[-1]
    assert job["status"] == "succeeded", job["error"]
    return job


def engine_hit(hit: dict[str, Any] | None) -> TreegrafterHit | None:
    """The job's hit as the engine's dataclass, `go_terms` a tuple again."""
    if hit is None:
        return None
    fields: dict[str, Any] = {**hit, "go_terms": tuple(hit["go_terms"])}
    return TreegrafterHit(**fields)


def assert_golden(job: dict[str, Any], name: str) -> None:
    expected = expected_hit(RESULTS / name / "result.tsv")
    assert differences(engine_hit(job["result"]["hit"]), expected) == []
    assert job["result"]["annotations"] == ANNOTATIONS


def test_the_forms_example_grafts_as_its_golden(client: TestClient) -> None:
    job = run(client, "apoe")

    assert_golden(job, "apoe")
    hit = job["result"]["hit"]
    assert (hit["panther_id"], hit["node_id"]) == ("PTHR18976:SF2", "AN163")
    # EBI's row has no graft point, so it's checked on its own.
    assert hit["graft_point"] == "PTN002498710"
    assert job["versions"]["data"] == [
        {"service": "treegrafter", "panther": RELEASE, "default": RELEASE == DEFAULT_RELEASE}
    ]


def test_a_family_that_cant_be_placed_keeps_the_family_alone(client: TestClient) -> None:
    job = run(client, "pthr11034")

    assert_golden(job, "pthr11034")
    hit = job["result"]["hit"]
    assert hit["panther_id"] == "PTHR11034"
    assert (hit["node_id"], hit["graft_point"], hit["protein_class"], hit["go_terms"]) == (
        None,
        None,
        None,
        [],
    )


def test_a_sequence_that_matches_no_family_has_no_hit(client: TestClient) -> None:
    job = run(client, "random300")

    assert_golden(job, "random300")
    assert job["result"] == {"hit": None, "annotations": ANNOTATIONS}


def test_a_graft_past_its_time_limit_raises_the_engines_timeout_error(
    monkeypatch: pytest.MonkeyPatch, fixture_data: Path
) -> None:
    # In this process, with a millisecond: the setting is whole seconds, at least 1, and a graft
    # on the fixture finishes in a few, so a job can't be made to reach its limit reliably.
    monkeypatch.setenv("PANTHER_DATA_DIR", str(fixture_data))
    request = TreegrafterInput.model_validate(
        {"sequence": sequence_of(GOLDEN, "apoe"), "panther": RELEASE}
    )

    with pytest.raises(TimeLimitError):
        run_treegrafter(request, timeout=0.001)

    # Beside it, with time enough, the same graft succeeds.
    assert run_treegrafter(request, timeout=300).hit is not None
