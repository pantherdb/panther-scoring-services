"""The PANTHER release of a scoring input, `panther`, on every service's model (openspec
add-panther-20: scoring-input, "PANTHER release of a scoring input", "cSNP's one release", "tools
takes no release", and "refmap organism is an organism code").

Step 3 serves 19 and 20 for refmap and hmmscore, with 19 the default, 19 alone for treegrafter
until 7.5, and 9 for cSNP. The check reads the engine's releases on every input, so the tests of
treegrafter with two releases, or of a release's own organisms, patch in made-up ones.
"""

from typing import Any, cast

import panther_engine.hmmscore as hmmscore_engine
import panther_engine.refmap as refmap_engine
import panther_engine.treegrafter as treegrafter_engine
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from job_helpers import DEFAULT_OPTIONS, score_with_a_fake_engine
from polling import submit_and_wait
from pydantic import BaseModel, ValidationError

from panther_api.jobs.csnp import CsnpInput
from panther_api.jobs.hmmscore import HmmscoreInput
from panther_api.jobs.refmap import RefmapInput
from panther_api.jobs.runner import JobRunner
from panther_api.jobs.tools import ToolsInput
from panther_api.jobs.treegrafter import TreegrafterInput
from panther_api.jobs.work import (
    HmmscoreJobRequest,
    RefmapJobRequest,
    TreegrafterJobRequest,
    run_job,
)
from panther_api.main import create_app

# One valid input of each service, without `panther`.
VALID: dict[str, tuple[type[BaseModel], dict[str, Any]]] = {
    "csnp": (CsnpInput, {"sequence": "MKVLWAALLV", "substitutions": ["L4P"], "species": "HUMAN"}),
    "refmap": (RefmapInput, {"organism": "ENDPU", "ids": ["U1G4Q5"]}),
    "hmmscore": (HmmscoreInput, {"sequence": "MKVLWAALLV"}),
    "treegrafter": (TreegrafterInput, {"sequence": "MKVLWAALLV"}),
}
# Each service's releases in step 3, its default, and how a message names its releases.
RELEASES = {
    "csnp": ("9",),
    "refmap": ("19", "20"),
    "hmmscore": ("19", "20"),
    "treegrafter": ("19",),
}
DEFAULTS = {"csnp": "9", "refmap": "19", "hmmscore": "19", "treegrafter": "19"}
LISTED = {"csnp": "9", "refmap": "19 or 20", "hmmscore": "19 or 20", "treegrafter": "19"}
NAMES = {"csnp": "cSNP", "refmap": "refmap", "hmmscore": "hmmscore", "treegrafter": "treegrafter"}
THREE = ["refmap", "hmmscore", "treegrafter"]
SERVED = [(service, release) for service, releases in RELEASES.items() for release in releases]


def validate(service: str, **changes: object) -> Any:
    model, data = VALID[service]
    return model.model_validate(data | changes)


def errors(service: str, **changes: object) -> list[tuple[tuple[str | int, ...], str]]:
    """Validate, expect a rejection, and return each error's `loc` and message."""
    with pytest.raises(ValidationError) as caught:
        validate(service, **changes)
    return [(tuple(error["loc"]), error["msg"]) for error in caught.value.errors()]


def message(service: str, releases: str) -> str:
    return f"Value error, The PANTHER release must be one that {NAMES[service]} serves: {releases}."


# A served release, and none.


@pytest.mark.parametrize(("service", "release"), SERVED)
def test_a_served_release_is_accepted(service: str, release: str) -> None:
    assert validate(service, panther=release).panther == release


@pytest.mark.parametrize("service", VALID)
def test_no_release_is_the_default(service: str) -> None:
    assert validate(service).panther == DEFAULTS[service]


# A release the service doesn't serve: one error, on `panther`, naming the releases, never the
# value. Each value is distinctive, so a message quoting it would be caught.


@pytest.mark.parametrize("service", THREE)
@pytest.mark.parametrize("panther", ["18", "21", "19.0", "PANTHER19", "../19", "", "X9X9X"])
def test_a_release_the_service_doesnt_serve_is_rejected(service: str, panther: str) -> None:
    assert errors(service, panther=panther) == [(("panther",), message(service, LISTED[service]))]


def test_treegrafter_refuses_20_until_it_serves_it() -> None:
    # 7.5 adds 20 to treegrafter's releases. Beside it, refmap and hmmscore take 20 (above).
    assert errors("treegrafter", panther="20") == [(("panther",), message("treegrafter", "19"))]


@pytest.mark.parametrize("panther", ["19", "20", "9.0", "X9X9X"])
def test_csnp_refuses_another_release(panther: str) -> None:
    assert errors("csnp", panther=panther) == [(("panther",), message("csnp", "9"))]


@pytest.mark.parametrize("service", VALID)
@pytest.mark.parametrize("panther", [19, 20, 9, None, ["19"], {"19": 1}])
def test_a_release_that_isnt_a_string_is_rejected(service: str, panther: object) -> None:
    assert errors(service, panther=panther) == [(("panther",), message(service, LISTED[service]))]


def test_tools_takes_no_release() -> None:
    with pytest.raises(ValidationError) as caught:
        ToolsInput.model_validate({"panther": "19"})

    assert [tuple(error["loc"]) for error in caught.value.errors()] == [("panther",)]
    assert ToolsInput.model_validate({}) == ToolsInput()


# Two releases for every service, as treegrafter's from 7.5: the check reads the engine's
# releases on every input.


@pytest.fixture
def two_releases(monkeypatch: pytest.MonkeyPatch) -> None:
    for service in THREE:
        monkeypatch.setattr(f"panther_engine.{service}.RELEASES", ("19", "20"))


@pytest.mark.usefixtures("two_releases")
@pytest.mark.parametrize("service", THREE)
@pytest.mark.parametrize("panther", ["19", "20"])
def test_either_served_release_is_accepted(service: str, panther: str) -> None:
    assert validate(service, panther=panther).panther == panther


@pytest.mark.usefixtures("two_releases")
@pytest.mark.parametrize("service", THREE)
def test_the_error_names_every_release(service: str) -> None:
    assert errors(service, panther="21") == [(("panther",), message(service, "19 or 20"))]


# refmap's organism, checked against the input's release.


@pytest.fixture
def endpu_only_in_19(monkeypatch: pytest.MonkeyPatch) -> None:
    """refmap serving made-up releases 19 and 20, with 20 the default: ENDPU only in 19."""
    codes = {"19": frozenset({"ENDPU", "ABSGL"}), "20": frozenset({"ABSGL"})}
    monkeypatch.setattr("panther_engine.refmap.RELEASES", ("19", "20"))

    def organism_codes(panther: str) -> frozenset[str]:
        return codes[panther]

    monkeypatch.setattr("panther_engine.refmap.organism_codes", organism_codes)


@pytest.mark.usefixtures("endpu_only_in_19")
def test_an_organism_of_another_release() -> None:
    # The model's default is fixed when the app is built, so 20 is named here, as the default
    # would be from step 4.
    assert validate("refmap", panther="19").organism == "ENDPU"
    assert errors("refmap", panther="20") == [
        (
            ("organism",),
            "Value error, The organism must be the code of an organism refmap maps for in "
            "PANTHER 20, such as ENDPU.",
        )
    ]


@pytest.mark.parametrize("organism", ["ENDPU", "HUMAN"])
def test_a_rejected_release_gets_one_error_whatever_the_organism(organism: str) -> None:
    assert errors("refmap", panther="18", organism=organism) == [
        (("panther",), message("refmap", LISTED["refmap"]))
    ]


def test_a_rejected_release_still_checks_the_organisms_shape() -> None:
    assert [loc for loc, _ in errors("refmap", panther="18", organism="endpu")] == [
        ("panther",),
        ("organism",),
    ]


# The schema (scoring-input, "The releases in the schema").


@pytest.fixture(scope="module")
def schemas() -> dict[str, Any]:
    return create_app().openapi()["components"]["schemas"]


@pytest.mark.parametrize(
    ("model", "release"),
    [
        ("CsnpInput", "9"),
        ("TreegrafterInput", "19"),
    ],
)
def test_one_release_is_a_const_in_the_schema(
    schemas: dict[str, Any], model: str, release: str
) -> None:
    entry = schemas[model]
    panther = entry["properties"]["panther"]

    assert "panther" not in entry["required"]
    assert (panther["type"], panther["const"], panther["default"]) == ("string", release, release)
    assert "enum" not in panther
    assert release in panther["description"]


@pytest.mark.parametrize("model", ["RefmapInput", "HmmscoreInput"])
def test_two_releases_are_an_enum_in_the_schema(schemas: dict[str, Any], model: str) -> None:
    entry = schemas[model]
    panther = entry["properties"]["panther"]

    assert "panther" not in entry["required"]
    assert (panther["type"], panther["enum"], panther["default"]) == ("string", ["19", "20"], "19")
    assert "const" not in panther
    assert "19 or 20" in panther["description"]
    assert "Left out, it's 19." in panther["description"]


def test_tools_has_no_release_in_the_schema(schemas: dict[str, Any]) -> None:
    assert "panther" not in schemas["ToolsInput"].get("properties", {})


# A job's release (openspec add-panther-20: scoring-jobs, "A job reads its PANTHER release").


def recorded(calls: list[str]) -> dict[str, Any]:
    """Stand-ins for the engine's entry points, each recording the release of the engine input it
    gets and returning an empty result."""

    def map_ids(request: refmap_engine.RefmapInput, **_: object) -> refmap_engine.RefmapResult:
        calls.append(request.panther)
        return refmap_engine.RefmapResult(organism=request.organism, mappings=())

    def score_hmm(
        request: hmmscore_engine.HmmscoreInput, **_: object
    ) -> hmmscore_engine.HmmscoreResult:
        calls.append(request.panther)
        return hmmscore_engine.HmmscoreResult(hit=None)

    def graft(
        request: treegrafter_engine.TreegrafterInput, **_: object
    ) -> treegrafter_engine.TreegrafterResult:
        calls.append(request.panther)
        return treegrafter_engine.TreegrafterResult(hit=None, annotations="2026-08-28")

    return {"refmap": map_ids, "hmmscore": score_hmm, "treegrafter": graft}


@pytest.mark.parametrize(
    ("service", "request_type", "entry", "release"),
    [
        ("refmap", RefmapJobRequest, "map_ids", "19"),
        ("refmap", RefmapJobRequest, "map_ids", "20"),
        ("hmmscore", HmmscoreJobRequest, "score", "19"),
        ("hmmscore", HmmscoreJobRequest, "score", "20"),
        ("treegrafter", TreegrafterJobRequest, "score", "19"),
    ],
)
def test_the_engine_gets_the_inputs_release(
    monkeypatch: pytest.MonkeyPatch,
    service: str,
    request_type: type[BaseModel],
    entry: str,
    release: str,
) -> None:
    # In this process: run_job is what a worker runs, and a patch doesn't reach a worker.
    calls: list[str] = []
    monkeypatch.setattr(f"panther_engine.{service}.{entry}", recorded(calls)[service])
    request: Any = request_type.model_validate(
        {"service": service, "input": VALID[service][1] | {"panther": release}}
    )

    run_job(request, DEFAULT_OPTIONS)

    assert calls == [release]


def test_a_rejected_release_is_a_422_and_creates_no_job(client: TestClient) -> None:
    body = {"service": "hmmscore", "input": {"sequence": "MKVLWAALLV", "panther": "21"}}

    response = client.post("/api/v1/jobs", json=body)

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    [error] = response.json()["errors"]
    assert error["loc"] == ["body", "hmmscore", "input", "panther"]
    assert error["msg"] == "The PANTHER release must be one that hmmscore serves: 19 or 20."
    assert "21" not in response.text
    assert len(cast(JobRunner, cast(FastAPI, client.app).state.jobs).store) == 0


@pytest.mark.parametrize("panther", ["19", "20"])
def test_a_named_release_is_accepted_as_a_job(client: TestClient, panther: str) -> None:
    body = {"service": "hmmscore", "input": {"sequence": "MKVLWAALLV", "panther": panther}}

    assert client.post("/api/v1/jobs", json=body).status_code == 202


def test_a_csnp_job_with_and_without_its_release_is_the_same_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("panther_api.jobs.runner.run_job", score_with_a_fake_engine)
    _, csnp_input = VALID["csnp"]

    with TestClient(create_app()) as client:
        named = submit_and_wait(client, {"service": "csnp", "input": csnp_input | {"panther": "9"}})
        unnamed = submit_and_wait(client, {"service": "csnp", "input": csnp_input})

    assert named["status"] == unnamed["status"] == "succeeded"
    assert named["result"] == unnamed["result"]
    for job in (named, unnamed):
        assert job["versions"]["data"] == [{"service": "csnp", "panther": "9", "default": True}]
