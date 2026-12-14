import json
import re
from typing import Any

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from panther_api.jobs.refmap import RefmapInput
from panther_api.main import create_app
from panther_api.openapi import REGENERATE_COMMAND, SCHEMA_PATH, render

PROBLEM = "application/problem+json"

router = APIRouter()


class Payload(BaseModel):
    count: int


@router.post("/test/validate")
def validate(payload: Payload) -> Payload:
    return payload


def served_schema(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/v1/openapi.json")
    assert response.status_code == 200
    return response.json()


def test_schema_lists_health_and_defines_problem(client: TestClient) -> None:
    schema = served_schema(client)

    assert "get" in schema["paths"]["/api/v1/health"]
    assert "Problem" in schema["components"]["schemas"]


def test_error_responses_are_problem_details(client: TestClient) -> None:
    responses = served_schema(client)["paths"]["/api/v1/health"]["get"]["responses"]

    for status in ("default", "500"):
        assert list(responses[status]["content"]) == [PROBLEM]
        assert responses[status]["content"][PROBLEM]["schema"] == {
            "$ref": "#/components/schemas/Problem"
        }


def test_route_without_input_has_no_422(client: TestClient) -> None:
    responses = served_schema(client)["paths"]["/api/v1/health"]["get"]["responses"]

    assert "422" not in responses


def test_route_with_a_body_documents_422_as_validation_problem() -> None:
    with TestClient(create_app(router)) as client:
        schema = served_schema(client)

    response = schema["paths"]["/api/v1/test/validate"]["post"]["responses"]["422"]
    assert response["content"][PROBLEM]["schema"] == {
        "$ref": "#/components/schemas/ValidationProblem"
    }
    assert "ValidationProblem" in schema["components"]["schemas"]


def test_fastapi_validation_error_schema_is_gone() -> None:
    with TestClient(create_app(router)) as client:
        schema = served_schema(client)

    assert "HTTPValidationError" not in json.dumps(schema)
    assert "#/components/schemas/ValidationError" not in json.dumps(schema)


def test_committed_schema_is_current() -> None:
    committed = SCHEMA_PATH.read_text(encoding="utf-8") if SCHEMA_PATH.exists() else ""

    assert committed == render(), (
        f"api/openapi.json is out of date. Regenerate it with `{REGENERATE_COMMAND}` "
        "from api/, and commit it with the change."
    )


def test_docs_page_loads_the_schema(client: TestClient) -> None:
    response = client.get("/api/v1/docs")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "/api/v1/openapi.json" in response.text


# The jobs contract.

SCHEMAS = "#/components/schemas/"


def test_job_request_is_a_union_tagged_by_service(client: TestClient) -> None:
    operation = served_schema(client)["paths"]["/api/v1/jobs"]["post"]
    body = operation["requestBody"]["content"]["application/json"]["schema"]

    assert body["oneOf"] == [
        {"$ref": f"{SCHEMAS}ToolsJobRequest"},
        {"$ref": f"{SCHEMAS}CsnpJobRequest"},
        {"$ref": f"{SCHEMAS}RefmapJobRequest"},
        {"$ref": f"{SCHEMAS}HmmscoreJobRequest"},
        {"$ref": f"{SCHEMAS}TreegrafterJobRequest"},
    ]
    assert body["discriminator"] == {
        "propertyName": "service",
        "mapping": {
            "tools": f"{SCHEMAS}ToolsJobRequest",
            "csnp": f"{SCHEMAS}CsnpJobRequest",
            "refmap": f"{SCHEMAS}RefmapJobRequest",
            "hmmscore": f"{SCHEMAS}HmmscoreJobRequest",
            "treegrafter": f"{SCHEMAS}TreegrafterJobRequest",
        },
    }


def test_submitting_documents_202_with_location(client: TestClient) -> None:
    responses = served_schema(client)["paths"]["/api/v1/jobs"]["post"]["responses"]

    assert "200" not in responses
    assert "Location" in responses["202"]["headers"]
    job = responses["202"]["content"]["application/json"]["schema"]
    assert job["discriminator"]["mapping"] == {
        "tools": f"{SCHEMAS}ToolsJob",
        "csnp": f"{SCHEMAS}CsnpJob",
        "refmap": f"{SCHEMAS}RefmapJob",
        "hmmscore": f"{SCHEMAS}HmmscoreJob",
        "treegrafter": f"{SCHEMAS}TreegrafterJob",
    }
    assert list(responses["422"]["content"]) == [PROBLEM]


def test_polling_documents_the_job_and_problems(client: TestClient) -> None:
    responses = served_schema(client)["paths"]["/api/v1/jobs/{job_id}"]["get"]["responses"]

    job = responses["200"]["content"]["application/json"]["schema"]
    assert job["oneOf"] == [
        {"$ref": f"{SCHEMAS}ToolsJob"},
        {"$ref": f"{SCHEMAS}CsnpJob"},
        {"$ref": f"{SCHEMAS}RefmapJob"},
        {"$ref": f"{SCHEMAS}HmmscoreJob"},
        {"$ref": f"{SCHEMAS}TreegrafterJob"},
    ]
    assert responses["default"]["content"][PROBLEM]["schema"] == {"$ref": f"{SCHEMAS}Problem"}


def test_job_status_is_a_named_enum(client: TestClient) -> None:
    status = served_schema(client)["components"]["schemas"]["JobStatus"]

    assert status["enum"] == ["queued", "running", "succeeded", "failed"]


@pytest.mark.parametrize(
    ("job_model", "result_model"),
    [
        ("ToolsJob", "ToolsResult"),
        ("CsnpJob", "CsnpResult"),
        ("RefmapJob", "RefmapResult"),
        ("HmmscoreJob", "HmmscoreResult"),
        ("TreegrafterJob", "TreegrafterResult"),
    ],
)
def test_job_result_and_error_are_required_and_nullable(
    client: TestClient, job_model: str, result_model: str
) -> None:
    job = served_schema(client)["components"]["schemas"][job_model]

    for field, model in (("result", result_model), ("error", "Problem")):
        assert field in job["required"]
        assert job["properties"][field]["anyOf"] == [
            {"$ref": f"{SCHEMAS}{model}"},
            {"type": "null"},
        ]


# The csnp job.

NULLABLE_STRING = {"anyOf": [{"type": "string"}, {"type": "null"}]}


def properties(schema: dict[str, Any], model: str) -> dict[str, Any]:
    """The model's properties, without their titles."""
    component = schema["components"]["schemas"][model]
    return {
        name: {key: value for key, value in prop.items() if key != "title"}
        for name, prop in component["properties"].items()
    }


def release_19() -> dict[str, Any]:
    """treegrafter's `panther` until 7.5, when it serves only 19 (openspec add-panther-20:
    scoring-input, "The releases in the schema")."""
    return {
        "type": "string",
        "const": "19",
        "default": "19",
        "description": "The PANTHER release whose data the job reads: 19. Left out, it's 19.",
    }


def releases_19_and_20() -> dict[str, Any]:
    """refmap's and hmmscore's `panther` in step 3, when each serves 19 and 20 and 19 is still the
    default: an `enum`, not a `const` (openspec add-panther-20: scoring-input, "The releases in
    the schema")."""
    return {
        "type": "string",
        "enum": ["19", "20"],
        "default": "19",
        "description": "The PANTHER release whose data the job reads: 19 or 20. Left out, it's 19.",
    }


def test_the_csnp_request_and_input(client: TestClient) -> None:
    schema = served_schema(client)
    components = schema["components"]["schemas"]

    assert properties(schema, "CsnpJobRequest") == {
        "service": {"type": "string", "const": "csnp"},
        "input": {"$ref": f"{SCHEMAS}CsnpInput"},
    }
    csnp_input = components["CsnpInput"]
    assert sorted(csnp_input["required"]) == ["sequence", "species", "substitutions"]
    assert csnp_input["additionalProperties"] is False
    assert csnp_input["properties"]["substitutions"]["type"] == "array"
    assert csnp_input["properties"]["substitutions"]["items"]["type"] == "string"
    # cSNP's one release, PANTHER 9, as a const: the field is the API's alone.
    assert properties(schema, "CsnpInput")["panther"] == {
        "type": "string",
        "const": "9",
        "default": "9",
        "description": "The PANTHER release whose data the job reads: 9. Left out, it's 9.",
    }


def test_the_csnp_result_in_the_schema(client: TestClient) -> None:
    schema = served_schema(client)
    components = schema["components"]["schemas"]

    assert sorted(components["CsnpResult"]["required"]) == ["family", "scores"]
    assert properties(schema, "CsnpResult") == {
        "family": NULLABLE_STRING,
        "scores": {"type": "array", "items": {"$ref": f"{SCHEMAS}SubstitutionScore"}},
    }
    score = components["SubstitutionScore"]
    assert sorted(score["required"]) == ["age", "message", "pdel", "substitution"]
    assert properties(schema, "SubstitutionScore") == {
        "substitution": {"type": "string"},
        "age": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "message": {"type": "string"},
        "pdel": NULLABLE_STRING,
    }


# The refmap job: its contract.


def test_the_refmap_request_and_input(client: TestClient) -> None:
    schema = served_schema(client)
    components = schema["components"]["schemas"]

    assert properties(schema, "RefmapJobRequest") == {
        "service": {"type": "string", "const": "refmap"},
        "input": {"$ref": f"{SCHEMAS}RefmapInput"},
    }
    refmap_input = components["RefmapInput"]
    assert sorted(refmap_input["required"]) == ["ids", "organism"]
    assert refmap_input["additionalProperties"] is False
    assert properties(schema, "RefmapInput")["panther"] == releases_19_and_20()
    assert refmap_input["properties"]["organism"] == {
        "type": "string",
        "title": "Organism",
        "pattern": "^[A-Z0-9]{1,5}$",
        "maxLength": 5,
    }
    ids = refmap_input["properties"]["ids"]
    assert ids["type"] == "array"
    assert (ids["minItems"], ids["maxItems"]) == (1, 100_000)
    assert ids["items"] == {
        "type": "string",
        "minLength": 1,
        "maxLength": 64,
        "pattern": "^[!-~]+$",
    }


def _schema_accepts(rules: dict[str, Any], value: str) -> bool:
    """Whether a JSON Schema string with these rules accepts `value`, as a client checks it.

    The pattern is ECMAScript's, where `$` is only the end of the string; Python's `$` also
    matches before a final newline, so it's swapped for `\\Z`.
    """
    pattern = rules["pattern"].removesuffix("$") + r"\Z"
    length_ok = rules.get("minLength", 0) <= len(value) <= rules["maxLength"]
    return length_ok and re.search(pattern, value) is not None


def _input_accepts(organism: str, an_id: str) -> tuple[bool, bool]:
    """Whether RefmapInput accepts the organism, and the ID, each on its own."""
    try:
        RefmapInput.model_validate({"organism": organism, "ids": [an_id]})
    except ValidationError as exc:
        locs = [error["loc"] for error in exc.errors()]
        return ("organism",) not in locs, ("ids", 0) not in locs
    return True, True


@pytest.mark.parametrize(
    "value",
    [
        "ENDPU",
        "HUMAN",
        "9BACT",
        "E",
        "human",
        "HUMANS",
        "HUMAN\n",
        "",
        "HU MN",
        "HUMÄN",
        "P04217",
        "P04217-2",
        "A0A024R161.1",
        "x" * 64,
        "x" * 65,
        "P04217 P01023",
        "P04217\t",
        "|;+,",
        "P0421é",
    ],
)
def test_the_refmap_schema_patterns_agree_with_validation(client: TestClient, value: str) -> None:
    properties_ = served_schema(client)["components"]["schemas"]["RefmapInput"]["properties"]

    organism_ok, id_ok = _input_accepts(value, value)

    # The schema carries the organism's shape; validation also checks it's one of the engine's
    # organisms, which the organism list gives. So the schema accepts every organism the API does.
    if organism_ok:
        assert _schema_accepts(properties_["organism"], value)
    assert _schema_accepts(properties_["ids"]["items"], value) == id_ok


def test_the_refmap_result_in_the_schema(client: TestClient) -> None:
    schema = served_schema(client)
    components = schema["components"]["schemas"]

    assert components["RefmapResult"]["required"] == ["organism", "mappings"]
    assert properties(schema, "RefmapResult") == {
        "organism": {"type": "string"},
        "mappings": {"type": "array", "items": {"$ref": f"{SCHEMAS}IdMapping"}},
    }
    assert sorted(components["IdMapping"]["required"]) == ["id", "panther_id"]
    assert properties(schema, "IdMapping") == {
        "id": {"type": "string"},
        "panther_id": NULLABLE_STRING,
    }


# The hmmscore job: its contract. Every service runs, so no 501 is documented.


def test_no_501_is_documented(client: TestClient) -> None:
    responses = served_schema(client)["paths"]["/api/v1/jobs"]["post"]["responses"]

    assert "501" not in responses
    assert "503" in responses


def test_the_hmmscore_request_and_input(client: TestClient) -> None:
    schema = served_schema(client)
    components = schema["components"]["schemas"]

    assert properties(schema, "HmmscoreJobRequest") == {
        "service": {"type": "string", "const": "hmmscore"},
        "input": {"$ref": f"{SCHEMAS}HmmscoreInput"},
    }
    hmmscore_input = components["HmmscoreInput"]
    assert hmmscore_input["required"] == ["sequence"]
    assert hmmscore_input["additionalProperties"] is False
    assert properties(schema, "HmmscoreInput") == {
        "sequence": {"type": "string", "maxLength": 1_000_000},
        "panther": releases_19_and_20(),
    }
    # The configured residue limit isn't in the schema, which must equal the committed one; the
    # description gives it in words (openspec add-hmmscore-job, design.md, decision 7).
    assert "10,000 by default" in hmmscore_input["description"]


def test_the_treegrafter_request_and_input(client: TestClient) -> None:
    schema = served_schema(client)
    components = schema["components"]["schemas"]

    assert properties(schema, "TreegrafterJobRequest") == {
        "service": {"type": "string", "const": "treegrafter"},
        "input": {"$ref": f"{SCHEMAS}TreegrafterInput"},
    }
    treegrafter_input = components["TreegrafterInput"]
    assert treegrafter_input["required"] == ["sequence"]
    assert treegrafter_input["additionalProperties"] is False
    assert properties(schema, "TreegrafterInput") == {
        "sequence": {"type": "string", "maxLength": 1_000_000},
        "panther": release_19(),
    }
    # The configured residue limit is the router's, given in words.
    assert "10,000 by default" in treegrafter_input["description"]


def test_the_treegrafter_result_in_the_schema(client: TestClient) -> None:
    # openspec scoring-jobs: treegrafter job shape.
    schema = served_schema(client)
    components = schema["components"]["schemas"]

    result = components["TreegrafterResult"]
    assert result["required"] == ["hit", "annotations"]
    assert properties(schema, "TreegrafterResult")["hit"] == {
        "anyOf": [{"$ref": f"{SCHEMAS}TreegrafterHit"}, {"type": "null"}]
    }
    assert properties(schema, "TreegrafterResult")["annotations"] == {"type": "string"}
    hit = components["TreegrafterHit"]
    fields = properties(schema, "TreegrafterHit")
    assert hit["required"] == list(fields)
    nullable = {"anyOf": [{"type": "string"}, {"type": "null"}]}
    assert {name: fields[name] for name in ("node_id", "graft_point", "protein_class")} == {
        "node_id": nullable,
        "graft_point": nullable,
        "protein_class": nullable,
    }
    assert fields["panther_id"] == {"type": "string"}
    assert fields["go_terms"] == {"type": "array", "items": {"type": "string"}}
    for name in ("score", "evalue", "domain_score", "domain_evalue"):
        assert fields[name] == {"type": "string"}, name
    for name in ("hmm_from", "hmm_to", "ali_from", "ali_to", "env_from", "env_to"):
        assert fields[name] == {"type": "integer"}, name


def test_the_hmmscore_result_in_the_schema(client: TestClient) -> None:
    schema = served_schema(client)
    components = schema["components"]["schemas"]

    assert components["HmmscoreResult"]["required"] == ["hit"]
    assert properties(schema, "HmmscoreResult") == {
        "hit": {"anyOf": [{"$ref": f"{SCHEMAS}HmmHit"}, {"type": "null"}]},
    }
    assert components["HmmHit"]["required"] == [
        "panther_id",
        "name",
        "evalue",
        "score",
        "alignment",
    ]
    assert properties(schema, "HmmHit") == {
        name: {"type": "string"} for name in ("panther_id", "name", "evalue", "score", "alignment")
    }


def test_the_versions_name_each_services_data(client: TestClient) -> None:
    schema = served_schema(client)
    components = schema["components"]["schemas"]

    assert "data" in components["Versions"]["required"]
    assert components["Versions"]["properties"]["data"]["items"] == {
        "$ref": f"{SCHEMAS}DataVersion"
    }
    assert sorted(components["DataVersion"]["required"]) == ["default", "panther", "service"]
    assert properties(schema, "DataVersion") == {
        "service": {"type": "string"},
        "panther": {"type": "string"},
        "default": {"type": "boolean"},
    }


# The cSNP species list.


def test_the_csnp_species_list_in_the_schema(client: TestClient) -> None:
    schema = served_schema(client)
    responses = schema["paths"]["/api/v1/csnp/species"]["get"]["responses"]

    body = responses["200"]["content"]["application/json"]["schema"]
    assert body["type"] == "array"
    assert body["items"] == {"$ref": f"{SCHEMAS}CsnpSpecies"}
    assert "Cache-Control" in responses["200"]["headers"]
    assert "422" not in responses
    species = schema["components"]["schemas"]["CsnpSpecies"]
    assert sorted(species["required"]) == ["code", "name"]
    assert properties(schema, "CsnpSpecies") == {
        "code": {"type": "string"},
        "name": {"type": "string"},
    }


def test_the_csnp_requests_species_is_not_an_enum(client: TestClient) -> None:
    # The species list is the endpoint above; the request keeps its validator.
    species = served_schema(client)["components"]["schemas"]["CsnpInput"]["properties"]["species"]

    assert species["type"] == "string"
    assert "enum" not in species
