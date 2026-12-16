"""GET /api/v1/refmap/organisms: refmap's organisms, from the engine (openspec api-service)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from panther_engine.refmap import (
    ORGANISM_GENES,
    ORGANISM_NAMES,
    GeneCounts,
    organism_codes,
)
from pydantic import TypeAdapter

from panther_api.jobs.refmap import RefmapInput
from panther_api.main import create_app
from panther_api.routers import refmap
from panther_api.routers.refmap import RefmapOrganism, organisms, organisms_json

PATH = "/api/v1/refmap/organisms"


def listed(client: TestClient, **params: str) -> list[dict[str, Any]]:
    response = client.get(PATH, params=params)
    assert response.status_code == 200
    return response.json()


def test_the_list_is_the_engines_organisms_in_its_order(client: TestClient) -> None:
    assert listed(client) == [
        {
            "code": code,
            "name": name,
            "genes": ORGANISM_GENES[code].genes,
            "genes_with_panther_id": ORGANISM_GENES[code].genes_with_panther_id,
        }
        for code, name in ORGANISM_NAMES.items()
    ]


def test_every_organism_is_listed_once(client: TestClient) -> None:
    codes = [item["code"] for item in listed(client, panther="19")]

    assert len(codes) == 1533
    assert len(set(codes)) == len(codes)
    assert set(codes) == organism_codes("19")


def test_an_organism_has_its_name_and_gene_counts(client: TestClient) -> None:
    assert {
        "code": "ENDPU",
        "name": "Endocarpon pusillum",
        "genes": 9228,
        "genes_with_panther_id": 7665,
    } in listed(client, panther="19")


def test_the_list_is_json_and_may_be_cached_for_an_hour(client: TestClient) -> None:
    response = client.get(PATH)

    assert response.headers["content-type"] == "application/json"
    assert response.headers["cache-control"] == "public, max-age=3600"


def test_the_list_needs_no_data(monkeypatch: Any) -> None:
    monkeypatch.setenv("PANTHER_DATA_DIR", "/nowhere")

    with TestClient(create_app()) as client:
        assert len(listed(client, panther="19")) == 1533


def test_the_refmap_request_accepts_every_listed_code(client: TestClient) -> None:
    for item in listed(client):
        RefmapInput.model_validate({"organism": item["code"], "ids": ["U1G4Q5"]})


def test_the_list_is_in_the_schema(client: TestClient) -> None:
    schema = client.get("/api/v1/openapi.json").json()
    entry = schema["components"]["schemas"]["RefmapOrganism"]

    assert sorted(entry["required"]) == ["code", "genes", "genes_with_panther_id", "name"]
    assert {name: value["type"] for name, value in entry["properties"].items()} == {
        "code": "string",
        "name": "string",
        "genes": "integer",
        "genes_with_panther_id": "integer",
    }
    assert PATH in schema["paths"]


def test_the_list_is_the_json_the_model_gives(client: TestClient) -> None:
    # Serialised once at import, not by FastAPI on each request: the bytes must be the model's.
    adapter = TypeAdapter(list[RefmapOrganism])

    assert client.get(PATH).content == adapter.dump_json(list(organisms("20")))


# The release (openspec add-panther-20: api-service, refmap routes take a PANTHER release).


def test_release_20_is_the_default_list(client: TestClient) -> None:
    assert listed(client, panther="20") == listed(client)


def test_release_20_lists_its_own_organisms(client: TestClient) -> None:
    # From 20's committed list, without the data: 1,457 organisms, 143 of 19's not among them.
    adapter = TypeAdapter(list[RefmapOrganism])
    response = client.get(PATH, params={"panther": "20"})
    codes = {item["code"] for item in response.json()}

    assert response.content == adapter.dump_json(list(organisms("20")))
    assert len(codes) == 1457
    assert len(organism_codes("19") - codes) == 143
    assert {
        "code": "ENDPU",
        "name": "Endocarpon pusillum",
        "genes": 9228,
        "genes_with_panther_id": 7678,
    } in response.json()


@pytest.mark.parametrize("panther", ["19", "20"])
def test_a_named_release_may_be_cached_for_an_hour(client: TestClient, panther: str) -> None:
    response = client.get(PATH, params={"panther": panther})

    assert response.headers["cache-control"] == "public, max-age=3600"


@pytest.mark.parametrize("panther", ["18", "21", "19.0", "PANTHER19", "../19", "", "X9X9X"])
def test_a_release_refmap_doesnt_serve_is_a_404(client: TestClient, panther: str) -> None:
    response = client.get(PATH, params={"panther": panther})

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["detail"] == (
        "refmap doesn't serve that PANTHER release. It serves 19 or 20."
    )
    assert "X9X9X" not in response.text


@pytest.fixture
def two_releases(monkeypatch: pytest.MonkeyPatch) -> Any:
    """refmap serving made-up releases 19 and 20, with 20 the default: ENDPU only in 19."""
    genes = ORGANISM_GENES["ENDPU"]
    names = {"19": {"ENDPU": "Endocarpon pusillum"}, "20": {"ABSGL": "Absidia glauca"}}
    monkeypatch.setattr("panther_engine.refmap.RELEASES", ("19", "20"))
    monkeypatch.setattr("panther_engine.refmap.DEFAULT_RELEASE", "20")

    def organism_names(panther: str) -> dict[str, str]:
        return names[panther]

    def organism_genes(panther: str) -> dict[str, GeneCounts]:
        return dict.fromkeys(names[panther], genes)

    monkeypatch.setattr(refmap, "organism_names", organism_names)
    monkeypatch.setattr(refmap, "organism_genes", organism_genes)
    organisms_json.cache_clear()
    yield
    organisms_json.cache_clear()


@pytest.mark.usefixtures("two_releases")
def test_each_release_lists_its_own_organisms(client: TestClient) -> None:
    assert [item["code"] for item in listed(client, panther="19")] == ["ENDPU"]
    assert [item["code"] for item in listed(client)] == ["ABSGL"]


def test_the_release_is_in_the_lists_schema(client: TestClient) -> None:
    schema = client.get("/api/v1/openapi.json").json()
    entry = schema["paths"][PATH]["get"]

    (parameter,) = entry["parameters"]
    assert (parameter["name"], parameter["in"], parameter["required"]) == (
        "panther",
        "query",
        False,
    )
    assert "19" in parameter["description"]
    assert "422" not in entry["responses"]
    assert "x-no-validation-problem" not in entry
