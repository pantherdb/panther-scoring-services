"""`treegrafter` jobs end to end: the API, a real worker, the engine, `hmmsearch`, EPA-ng and the
engine's committed fixture of three families, for each release (scoring-jobs: treegrafter job
grafts with the engine).

Skipped without `hmmsearch` and EPA-ng at the image's versions, as natively on Windows and in CI's
`api` job; CI's `api-image` job runs them on both architectures. No `data` marker: the fixture is
in the repository, and a pytest fixture installs it in a temporary data folder through the
engine's `panther_engine.treegrafter.parity` (openspec add-treegrafter-job, design.md, decision
9). Each job's hit is compared with the engine's golden through `differences()`, which leaves out
the graft point, since EBI's row doesn't have it.

Each release's jobs run on its own fixture and goldens, and name their release, so a change of the
default changes none of them (openspec add-panther-20, design.md, decision 10).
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
# Release 20's goldens, fixture and annotation release, in their folders beside 19's.
GOLDEN_20 = GOLDEN / "20"
FIXTURE_20 = FIXTURE / "20"
RESULTS_20 = GOLDEN_20 / "parity" / "fixture"
ANNOTATIONS_20 = "2026-12-15"
CASES_20 = {case.name for case in read_cases(GOLDEN_20)}


@pytest.fixture(scope="module")
def fixture_data() -> Iterator[Path]:
    """Release 19's fixture, installed once for the module in a temporary data folder."""
    with data_folder("fixture", None, FIXTURE, panther="19") as folder:
        yield folder


@pytest.fixture(scope="module")
def fixture_data_20() -> Iterator[Path]:
    """Release 20's fixture, installed once for the module in a temporary data folder."""
    with data_folder("fixture", None, FIXTURE_20, panther="20") as folder:
        yield folder


def serving(monkeypatch: pytest.MonkeyPatch, folder: Path) -> Iterator[TestClient]:
    """An app whose workers run the real work on `folder`. The workers start with the first job,
    so they inherit `PANTHER_DATA_DIR` from here."""
    monkeypatch.setattr("panther_api.jobs.runner.run_job", run_job)
    monkeypatch.setenv("PANTHER_DATA_DIR", str(folder))
    with TestClient(create_app()) as client:
        yield client


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, fixture_data: Path) -> Iterator[TestClient]:
    """An app grafting on release 19's fixture."""
    yield from serving(monkeypatch, fixture_data)


@pytest.fixture
def client_20(monkeypatch: pytest.MonkeyPatch, fixture_data_20: Path) -> Iterator[TestClient]:
    """An app grafting on release 20's fixture."""
    yield from serving(monkeypatch, fixture_data_20)


def run(
    client: TestClient, name: str, golden: Path = GOLDEN, release: str = RELEASE
) -> dict[str, Any]:
    assert name in (CASES if golden == GOLDEN else CASES_20)
    response = client.post(
        "/api/v1/jobs",
        json={
            "service": "treegrafter",
            "input": {"sequence": sequence_of(golden, name), "panther": release},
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


def assert_golden(
    job: dict[str, Any], name: str, results: Path = RESULTS, annotations: str = ANNOTATIONS
) -> None:
    expected = expected_hit(results / name / "result.tsv")
    assert differences(engine_hit(job["result"]["hit"]), expected) == []
    assert job["result"]["annotations"] == annotations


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


# Release 20 (scoring-jobs, "Release 20 (treegrafter)"), on its own fixture and goldens.


def run_20(client: TestClient, name: str) -> dict[str, Any]:
    job = run(client, name, GOLDEN_20, "20")
    assert_golden(job, name, RESULTS_20, ANNOTATIONS_20)
    return job


def test_release_20s_example_grafts_as_release_20s_golden(client_20: TestClient) -> None:
    job = run_20(client_20, "apoe")

    hit = job["result"]["hit"]
    # 20's tree, not 19's: the same subfamily, at AN113, where 19's places it at AN163.
    assert (hit["panther_id"], hit["node_id"]) == ("PTHR18976:SF2", "AN113")
    assert hit["graft_point"] == "PTN002498710"
    assert job["versions"]["data"] == [
        {"service": "treegrafter", "panther": "20", "default": DEFAULT_RELEASE == "20"}
    ]


def test_release_20_places_a_family_19_cant(client_20: TestClient) -> None:
    # In 19, PTHR11034 is one of the ten families that can't be placed (above); in 20 it is.
    job = run_20(client_20, "pthr11034")

    hit = job["result"]["hit"]
    assert (hit["panther_id"], hit["node_id"], hit["graft_point"]) == (
        "PTHR11034:SF18",
        "AN121",
        "PTN000112071",
    )


def test_a_sequence_that_matches_no_family_has_no_hit_on_release_20(
    client_20: TestClient,
) -> None:
    job = run_20(client_20, "random300")

    assert job["result"] == {"hit": None, "annotations": ANNOTATIONS_20}
