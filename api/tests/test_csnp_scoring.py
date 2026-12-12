"""`csnp` jobs end to end: the API, a real worker, the engine, `blastp` and the cSNP data sample.

Skipped without `blastp` or the sample, as natively on Windows and in CI's `api` job. Run them in
the API image (docs/testing/api.md, "Tests With the Tools and Data"). The expected scores are the
engine's goldens: the release sample's proteins and substitutions, scored as spec §7.3 gives them,
and the form's example, human APOE, as the legacy scripts scored it (`example/apoe.out`).
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from markers import REPO_ROOT, data_folder
from polling import poll

from panther_api.jobs.work import run_job
from panther_api.main import create_app

pytestmark = [pytest.mark.tools("blastp"), pytest.mark.data("csnp")]

GOLDEN = REPO_ROOT / "engine" / "tests" / "golden" / "csnp"
EXAMPLE_GOLDEN = GOLDEN / "example"
# A search takes seconds; the first job also starts a worker.
POLL_TIMEOUT = 300.0


def sample_fasta() -> dict[str, str]:
    """The release's sample.fasta, as FASTA text with its header, by id."""
    proteins: dict[str, list[str]] = {}
    name = ""
    for line in (GOLDEN / "release" / "sample.fasta").read_text().splitlines():
        if line.startswith(">"):
            name = line[1:].strip()
            proteins[name] = [line]
        elif line.strip():
            proteins[name].append(line.strip())
    return {name: "\n".join(lines) for name, lines in proteins.items()}


def expected_scores(
    inputs_file: Path = GOLDEN / "release" / "sample.input",
    outputs_file: Path = GOLDEN / "spec" / "sample.out",
) -> dict[str, list[dict[str, Any]]]:
    """A golden's rows by protein, in order, as the job's scores: the token as a website user
    types it, then the age, message and pDel. By default, spec §7.3's."""
    inputs = inputs_file.read_text().splitlines()
    outputs = outputs_file.read_text().splitlines()
    rows: dict[str, list[dict[str, Any]]] = {}
    for line, output in zip(inputs, outputs, strict=True):
        _, protein, position, residues = line.split("|")
        wild_type, mutant = residues.split(";")
        _, _, family, age, message, pdel = output.split(",")
        rows.setdefault(protein, []).append(
            {
                "family": family,
                "score": {
                    "substitution": f"{wild_type}{position}{mutant.strip()}",
                    "age": int(age),
                    "message": message,
                    "pdel": pdel,
                },
            }
        )
    return rows


def example_sequence() -> str:
    """The form's example as the form sends it: `apoe.fasta`'s residue lines, without its
    header, as `frontend/src/features/csnp/example.ts` has them."""
    lines = (EXAMPLE_GOLDEN / "apoe.fasta").read_text().splitlines()
    return "\n".join(line.strip() for line in lines if line.strip() and not line.startswith(">"))


PROTEINS = sample_fasta()
EXPECTED = expected_scores()
# The form's example, human APOE, and the legacy scripts' scores for it (add-apoe-to-csnp-sample),
# under the id the engine gives its one protein.
EXAMPLE = expected_scores(EXAMPLE_GOLDEN / "apoe.input", EXAMPLE_GOLDEN / "apoe.out")["P0001"]


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """An app whose workers run the real work, with the data folder the markers checked. The
    workers start with the first job, so they inherit `PANTHER_DATA_DIR` from here."""
    monkeypatch.setattr("panther_api.jobs.runner.run_job", run_job)
    monkeypatch.setenv("PANTHER_DATA_DIR", str(data_folder()))
    with TestClient(create_app()) as client:
        yield client


def run(
    client: TestClient, sequence: str, substitutions: list[str], species: str = "HUMAN"
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/jobs",
        json={
            "service": "csnp",
            "input": {"sequence": sequence, "substitutions": substitutions, "species": species},
        },
    )
    assert response.status_code == 202, response.text
    return poll(client, response.json()["id"], timeout=POLL_TIMEOUT, interval=0.2)[-1]


@pytest.mark.parametrize("protein", ["P26439", "Q9H2F3", "P78314"])
def test_a_sample_protein_gets_its_spec_7_3_scores(client: TestClient, protein: str) -> None:
    rows = EXPECTED[protein]

    job = run(client, PROTEINS[protein], [row["score"]["substitution"] for row in rows])

    assert job["status"] == "succeeded", job["error"]
    assert job["result"] == {
        "family": rows[0]["family"],
        "scores": [row["score"] for row in rows],
    }
    assert job["versions"]["data"] == [{"service": "csnp", "panther": "9", "default": True}]


def test_the_forms_example_gets_the_legacy_scripts_scores(client: TestClient) -> None:
    # openspec test-csnp-example: the example, as the form sends it, against apoe.out.
    job = run(client, example_sequence(), [row["score"]["substitution"] for row in EXAMPLE])

    assert job["status"] == "succeeded", job["error"]
    assert job["result"] == {
        "family": EXAMPLE[0]["family"],
        "scores": [row["score"] for row in EXAMPLE],
    }
    assert job["versions"]["data"] == [{"service": "csnp", "panther": "9", "default": True}]


def test_a_species_without_a_hit_succeeds_with_no_family(client: TestClient) -> None:
    job = run(client, PROTEINS["P26439"], ["A10E"], species="PLAF7")

    assert job["status"] == "succeeded"
    assert job["result"] == {
        "family": None,
        "scores": [
            {
                "substitution": "A10E",
                "age": None,
                "message": "Not scored: No PANTHER family for input sequence",
                "pdel": None,
            }
        ],
    }


def test_a_sequence_blast_cant_read_fails_the_job_with_a_422(client: TestClient) -> None:
    # Printable ASCII, so the API accepts it; blastp 2.17.0 can't read it (divergence 8).
    job = run(client, "1234567890", ["A10E"])

    assert job["status"] == "failed"
    assert job["result"] is None
    assert job["error"]["status"] == 422
    assert job["error"]["detail"].startswith("The sequence can't be read as a protein sequence.")
    assert "BLAST" not in job["error"]["detail"]
    assert "/" not in job["error"]["detail"]


def test_the_log_has_the_jobs_size_and_none_of_its_input(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    # openspec add-api-logging; api-service: No user data in the log, A cSNP job.
    rows = EXPECTED["P26439"]
    substitutions = [row["score"]["substitution"] for row in rows]
    residues = "".join(PROTEINS["P26439"].splitlines()[1:])

    job = run(client, PROTEINS["P26439"], substitutions)

    assert job["status"] == "succeeded", job["error"]
    [line] = [
        record.getMessage()
        for record in caplog.records
        if record.name == "panther_api.jobs.runner" and job["id"] in record.getMessage()
    ]
    assert f"csnp, HUMAN, {len(residues)} residues, {len(substitutions)} substitutions" in line
    text = caplog.text
    assert residues[:20] not in text
    assert residues[-20:] not in text
    for substitution in substitutions:
        assert substitution not in text
