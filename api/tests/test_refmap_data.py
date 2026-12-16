"""`refmap` jobs against the real PANTHER 19 and 20 releases: the API, a real worker, the engine
and the refmap data (openspec scoring-jobs, refmap job maps with the engine; refmap job shape;
api-service, refmap organism classification).

Each test's marker names the releases whose data it reads, and each job names its release, so a
change of the default changes none of them (openspec add-panther-20, design.md, decision 10).
Skipped without the data, as in CI's `api` job; fetch it with `panther-engine refmap data fetch
--panther <release>` (docs/testing/api.md, "The refmap Data"). CI's `api-image` job runs them with
the data required.
"""

import time
from collections.abc import Iterator
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from markers import data_folder
from panther_engine import refmap as engine
from polling import submit_and_wait
from pydantic_core import to_json
from refmap_golden import EXAMPLE_IDS, EXAMPLE_PANTHER_IDS, ORGANISM, RELEASE, gene_list_20

from panther_api.jobs.models import JOB_ADAPTER, RefmapJob
from panther_api.jobs.refmap import MOST_IDS
from panther_api.jobs.runner import JobRunner
from panther_api.jobs.work import run_job
from panther_api.main import create_app

DATA_19 = pytest.mark.data("refmap", panther="19")
DATA_20 = pytest.mark.data("refmap", panther="20")

LARGEST = "ARAVE"
"""The organism with the most genes, 246,021, so 100,000 of its own IDs are a real large job."""

MOST_RESULT_BYTES = 8_000_000
"""A bound on 100,000 mappings' JSON, about 4 MB: models of them would take about 59 MB."""

MOST_POLL_SECONDS = 2.0
"""A generous bound on a poll of the large job: it returns stored bytes, about 10 ms locally."""


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """A client whose jobs run the real work, against the data folder the markers checked."""
    monkeypatch.setenv("PANTHER_DATA_DIR", str(data_folder()))
    monkeypatch.setattr("panther_api.jobs.runner.run_job", run_job)
    with TestClient(create_app()) as client:
        yield client


def first_ids(organism: str, number: int) -> list[str]:
    """The first `number` IDs of the organism's classification file, in its order."""
    folder = data_folder() / "refmap" / RELEASE / "panther_classification"
    with (folder / organism).open(encoding="latin-1", newline="\n") as lines:
        return [line.partition("\t")[0] for _, line in zip(range(number), lines, strict=False)]


@DATA_19
def test_the_example_maps_as_map_panther_pl_gave_it(client: TestClient) -> None:
    body = {
        "service": "refmap",
        "input": {"organism": ORGANISM, "ids": list(EXAMPLE_IDS), "panther": RELEASE},
    }

    job = submit_and_wait(client, body)

    assert job["status"] == "succeeded", job
    assert job["result"] == {
        "organism": ORGANISM,
        "mappings": [
            {"id": an_id, "panther_id": panther_id}
            for an_id, panther_id in zip(EXAMPLE_IDS, EXAMPLE_PANTHER_IDS, strict=True)
        ],
    }


@DATA_19
def test_a_job_of_100000_ids_is_kept_small_and_polls_fast(client: TestClient) -> None:
    ids = first_ids(LARGEST, MOST_IDS)
    assert len(ids) == MOST_IDS
    expected = engine.map_ids(
        engine.RefmapInput(organism=LARGEST, ids=tuple(ids), panther=RELEASE),
        data_dir=data_folder(),
    )

    job = submit_and_wait(
        client,
        {"service": "refmap", "input": {"organism": LARGEST, "ids": ids, "panther": RELEASE}},
        timeout=300.0,
    )
    start = time.perf_counter()
    polled = client.get(f"/api/v1/jobs/{job['id']}")
    poll_seconds = time.perf_counter() - start

    assert job["status"] == "succeeded", job["error"]
    parsed = JOB_ADAPTER.validate_json(polled.content)
    assert isinstance(parsed, RefmapJob)
    assert parsed.result is not None
    assert parsed.result.organism == LARGEST
    assert [(item.id, item.panther_id) for item in parsed.result.mappings] == [
        (item.id, item.panther_id) for item in expected.mappings
    ]
    # What the store keeps for the job: its result's JSON, and nothing else counted.
    kept = cast(JobRunner, cast(FastAPI, client.app).state.jobs).store.results_bytes
    assert kept == len(to_json(parsed.result))
    assert kept < MOST_RESULT_BYTES
    assert poll_seconds < MOST_POLL_SECONDS


@pytest.mark.parametrize(
    "release",
    [pytest.param("19", marks=DATA_19), pytest.param("20", marks=DATA_20)],
)
def test_every_organisms_classification_is_its_file_as_the_engine_reads_it(
    client: TestClient, release: str
) -> None:
    """`GET /refmap/organisms/{code}/classification` for each of the release's organisms, 1,533
    in 19 and 1,457 in 20, gzipped and not: its mappings are the engine's
    `classification_mappings` of the organism's file, which the engine's release tests check
    rebuild the published file byte for byte (openspec api-service, refmap organism
    classification)."""
    if not engine.classification_json_file(ORGANISM, data_folder(), panther=release).is_file():
        pytest.skip(f"needs the classification JSON: refmap data build-json --panther {release}")
    for code in sorted(engine.organism_codes(release)):
        response = client.get(
            f"/api/v1/refmap/organisms/{code}/classification", params={"panther": release}
        )
        assert response.status_code == 200, code
        assert response.headers["content-encoding"] == "gzip", code
        assert response.json() == {
            "organism": code,
            "mappings": [
                {"id": item.id, "panther_id": item.panther_id}
                for item in engine.classification_mappings(code, data_folder(), panther=release)
            ],
        }, code
    plain = client.get(
        f"/api/v1/refmap/organisms/{ORGANISM}/classification",
        params={"panther": release},
        headers={"Accept-Encoding": "identity"},
    )
    assert "content-encoding" not in plain.headers
    assert len(plain.json()["mappings"]) == engine.organism_genes(release)[ORGANISM].genes


# Release 20 (scoring-jobs, "Release 20 (refmap)").


@DATA_20
def test_release_20s_test_list_maps_as_its_golden(client: TestClient) -> None:
    ids, panther_ids = gene_list_20()
    body = {"service": "refmap", "input": {"organism": ORGANISM, "ids": ids, "panther": "20"}}

    job = submit_and_wait(client, body)

    assert job["status"] == "succeeded", job["error"]
    assert job["result"] == {
        "organism": ORGANISM,
        "mappings": [
            {"id": an_id, "panther_id": panther_id}
            for an_id, panther_id in zip(ids, panther_ids, strict=True)
        ],
    }
    assert len(ids) == 450
    assert job["versions"]["data"] == [
        {"service": "refmap", "panther": "20", "default": engine.DEFAULT_RELEASE == "20"}
    ]


@DATA_19
@DATA_20
def test_each_job_maps_the_example_in_the_release_it_names(client: TestClient) -> None:
    # The same six IDs, one job per release: two of them map differently in 20.
    jobs = {
        release: submit_and_wait(
            client,
            {
                "service": "refmap",
                "input": {"organism": ORGANISM, "ids": list(EXAMPLE_IDS), "panther": release},
            },
        )
        for release in ("19", "20")
    }

    mapped = {
        release: [item["panther_id"] for item in job["result"]["mappings"]]
        for release, job in jobs.items()
    }
    assert mapped == {
        "19": list(EXAMPLE_PANTHER_IDS),
        "20": [
            "PTHR11360:SF130",
            "PTHR21058:SF3",
            "PTHR42765:SF2",
            "PTHR28011",
            "PTHR13401:SF3",
            None,
        ],
    }
    assert [job["versions"]["data"][0]["panther"] for job in jobs.values()] == ["19", "20"]
