from importlib.metadata import version
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from panther_engine.core.tools import TOOLS, ToolReport
from panther_engine.csnp import DATA_VERSION as CSNP_DATA_VERSION
from panther_engine.hmmscore import DATA_VERSION as HMMSCORE_DATA_VERSION
from panther_engine.refmap import DATA_VERSION as REFMAP_DATA_VERSION
from panther_engine.treegrafter import DATA_VERSION as TREEGRAFTER_DATA_VERSION

from panther_api.main import create_app
from panther_api.versions import read_versions

# The directory in conftest's fake report paths. No response may contain it.
FAKE_TOOLS_DIR = "fake-tools"


def use_reports(monkeypatch: pytest.MonkeyPatch, *reports: ToolReport) -> None:
    monkeypatch.setattr("panther_api.versions.report_tools", lambda: list(reports))


def test_fake_report_matches_the_engine(fake_tools: tuple[ToolReport, ...]) -> None:
    assert [report.name for report in fake_tools] == [tool.name for tool in TOOLS]
    assert all(report.path and FAKE_TOOLS_DIR in report.path.parts for report in fake_tools)


def test_read_versions_gives_the_package_versions() -> None:
    versions = read_versions()

    assert versions.api == version("panther-api")
    assert versions.engine == version("panther-engine")


def test_read_versions_keeps_the_engine_order() -> None:
    names = [tool.name for tool in read_versions().tools]

    assert names == ["blastp", "hmmscan", "hmmsearch", "epa-ng"]


def test_missing_and_unreadable_tools_are_null(monkeypatch: pytest.MonkeyPatch) -> None:
    use_reports(
        monkeypatch,
        ToolReport("blastp", None, None),
        ToolReport("hmmscan", Path("/opt/tools/bin/hmmscan"), None),
    )

    tools = {tool.name: tool.version for tool in read_versions().tools}

    assert tools == {"blastp": None, "hmmscan": None}


def test_read_versions_names_each_services_releases_and_default() -> None:
    assert [(item.service, item.panther, item.default) for item in read_versions().data] == [
        ("csnp", CSNP_DATA_VERSION, True),
        ("refmap", REFMAP_DATA_VERSION, True),
        ("refmap", "20", False),
        ("hmmscore", HMMSCORE_DATA_VERSION, True),
        ("hmmscore", "20", False),
        ("treegrafter", TREEGRAFTER_DATA_VERSION, True),
        ("treegrafter", "20", False),
    ]
    # cSNP's frozen PANTHER 9 data (CLAUDE.md), and refmap's, hmmscore's and treegrafter's
    # default, PANTHER 19 until step 4, whatever the engine calls the constants.
    assert (
        CSNP_DATA_VERSION,
        REFMAP_DATA_VERSION,
        HMMSCORE_DATA_VERSION,
        TREEGRAFTER_DATA_VERSION,
    ) == ("9", "19", "19", "19")


def test_the_data_version_doesnt_need_the_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PANTHER_DATA_DIR", raising=False)

    assert [item.panther for item in read_versions().data] == [
        "9",
        "19",
        "20",
        "19",
        "20",
        "19",
        "20",
    ]


@pytest.mark.parametrize(
    ("service", "panther", "data"),
    [
        ("csnp", "9", [("csnp", "9")]),
        ("refmap", "19", [("refmap", "19")]),
        ("refmap", "20", [("refmap", "20")]),
        ("hmmscore", "19", [("hmmscore", "19")]),
        ("hmmscore", "20", [("hmmscore", "20")]),
        ("treegrafter", "19", [("treegrafter", "19")]),
        ("treegrafter", "20", [("treegrafter", "20")]),
        ("tools", None, []),
    ],
)
def test_a_job_carries_only_its_releases_data(
    service: str, panther: str | None, data: list[tuple[str, str]]
) -> None:
    versions = read_versions()

    for_job = versions.for_job(service, panther)

    assert [(item.service, item.panther) for item in for_job.data] == data
    assert for_job.model_dump(exclude={"data"}) == versions.model_dump(exclude={"data"})


def test_each_service_has_one_default() -> None:
    data = read_versions().data

    for service in ("csnp", "refmap", "hmmscore", "treegrafter"):
        assert [item.default for item in data if item.service == service].count(True) == 1


@pytest.fixture
def hmmscore_defaults_to_20(monkeypatch: pytest.MonkeyPatch) -> None:
    """hmmscore serving 19 and 20, with 20 the default, as from step 4."""
    monkeypatch.setattr("panther_engine.hmmscore.DEFAULT_RELEASE", "20")


@pytest.mark.usefixtures("hmmscore_defaults_to_20")
def test_every_release_is_listed_in_order_with_its_default() -> None:
    data = [item.model_dump() for item in read_versions().data]

    assert data == [
        {"service": "csnp", "panther": "9", "default": True},
        {"service": "refmap", "panther": "19", "default": True},
        {"service": "refmap", "panther": "20", "default": False},
        {"service": "hmmscore", "panther": "19", "default": False},
        {"service": "hmmscore", "panther": "20", "default": True},
        {"service": "treegrafter", "panther": "19", "default": True},
        {"service": "treegrafter", "panther": "20", "default": False},
    ]


@pytest.mark.usefixtures("hmmscore_defaults_to_20")
@pytest.mark.parametrize(
    ("panther", "data"),
    [
        ("19", [{"service": "hmmscore", "panther": "19", "default": False}]),
        ("20", [{"service": "hmmscore", "panther": "20", "default": True}]),
    ],
)
def test_a_job_carries_the_entry_of_the_release_it_reads(
    panther: str, data: list[dict[str, object]]
) -> None:
    for_job = read_versions().for_job("hmmscore", panther)

    assert [item.model_dump() for item in for_job.data] == data


def test_read_versions_leaves_out_the_paths() -> None:
    assert FAKE_TOOLS_DIR not in read_versions().model_dump_json()


def test_versions_lists_every_tool(client: TestClient) -> None:
    response = client.get("/api/v1/versions")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {
        "api": version("panther-api"),
        "engine": version("panther-engine"),
        "tools": [
            {"name": "blastp", "version": "2.17.0"},
            {"name": "hmmscan", "version": "3.4"},
            {"name": "hmmsearch", "version": "3.4"},
            {"name": "epa-ng", "version": "0.3.8"},
        ],
        "data": [
            {"service": "csnp", "panther": "9", "default": True},
            {"service": "refmap", "panther": "19", "default": True},
            {"service": "refmap", "panther": "20", "default": False},
            {"service": "hmmscore", "panther": "19", "default": True},
            {"service": "hmmscore", "panther": "20", "default": False},
            {"service": "treegrafter", "panther": "19", "default": True},
            {"service": "treegrafter", "panther": "20", "default": False},
        ],
    }


def test_a_missing_tool_is_listed_as_null(
    monkeypatch: pytest.MonkeyPatch, fake_tools: tuple[ToolReport, ...]
) -> None:
    present = [report for report in fake_tools if report.name != "epa-ng"]
    use_reports(monkeypatch, *present, ToolReport("epa-ng", None, None))

    with TestClient(create_app()) as client:
        response = client.get("/api/v1/versions")

    assert response.status_code == 200
    assert response.json()["tools"] == [
        {"name": "blastp", "version": "2.17.0"},
        {"name": "hmmscan", "version": "3.4"},
        {"name": "hmmsearch", "version": "3.4"},
        {"name": "epa-ng", "version": None},
    ]


def test_versions_response_has_no_paths(client: TestClient) -> None:
    assert FAKE_TOOLS_DIR not in client.get("/api/v1/versions").text


def test_versions_are_read_once_at_startup(
    monkeypatch: pytest.MonkeyPatch, fake_tools: tuple[ToolReport, ...]
) -> None:
    calls = 0

    def counting_report() -> list[ToolReport]:
        nonlocal calls
        calls += 1
        return list(fake_tools)

    monkeypatch.setattr("panther_api.versions.report_tools", counting_report)

    with TestClient(create_app()) as client:
        assert calls == 1
        bodies = [client.get("/api/v1/versions").json() for _ in range(3)]

    assert calls == 1
    assert bodies[0] == bodies[1] == bodies[2]


def test_a_failing_tool_report_leaves_health_and_versions_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_report() -> list[ToolReport]:
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    monkeypatch.setattr("panther_api.versions.report_tools", failing_report)

    with TestClient(create_app()) as client:
        health = client.get("/api/v1/health")
        tools = client.get("/api/v1/versions").json()["tools"]

    assert health.status_code == 200
    assert tools == [{"name": tool.name, "version": None} for tool in TOOLS]
