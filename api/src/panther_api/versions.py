"""The versions behind every answer: the API's, the engine's, each service's data and each
external tool's.

The image fixes all of them, so the app reads them once when it starts (main.py), and every job
carries them, with only the data it read: its service's entry for its release (`Versions.for_job`).
"""

import logging
from importlib.metadata import version as package_version

import panther_engine.csnp
import panther_engine.hmmscore
import panther_engine.refmap
import panther_engine.treegrafter
from panther_engine.core.tools import TOOLS, report_tools
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class DataVersion(BaseModel):
    """A PANTHER release a scoring service serves, such as "9" for cSNP's frozen PANTHER 9 data,
    or "19" for refmap's, hmmscore's and treegrafter's. `default` is true for the release a
    request that names none reads, one per service. It names a release the engine serves, not
    whether its data is installed."""

    service: str
    panther: str
    default: bool


class ToolVersion(BaseModel):
    """An external tool and the version it reports: null if it's missing or can't be read."""

    name: str
    version: str | None


class Versions(BaseModel):
    """The API, engine, tool and data versions. Never includes where a tool or data was found.

    The versions report lists every release of every ported service's data. A job's `versions`
    list only the one it read, and none for a `tools` job, which reads no data.
    """

    api: str
    engine: str
    tools: list[ToolVersion]
    data: list[DataVersion]

    def for_job(self, service: str, panther: str | None) -> "Versions":
        """The versions a job of `service` for release `panther` carries: these, with only that
        release's entry, so a refmap job for 19 names PANTHER 19, and not cSNP's 9 or another
        refmap release. A job that reads no data, such as `tools`, gives no release and gets
        none."""
        return self.model_copy(
            update={
                "data": [
                    item
                    for item in self.data
                    if item.service == service and item.panther == panther
                ]
            }
        )


def read_versions() -> Versions:
    """Read the versions. This runs each tool's version command, so call it once, off the loop.

    If the tool report itself fails, every tool's version is null: the app still starts, and its
    health check never depends on the tools.
    """
    try:
        tools = [ToolVersion(name=report.name, version=report.version) for report in report_tools()]
    except Exception:
        logger.exception("Could not read the external tools' versions")
        tools = [ToolVersion(name=tool.name, version=None) for tool in TOOLS]
    return Versions(
        api=package_version("panther-api"),
        engine=package_version("panther-engine"),
        tools=tools,
        data=data_versions(),
    )


def service_releases() -> list[tuple[str, tuple[str, ...], str]]:
    """Each ported service, in the order the services were ported, with the releases it serves,
    in ascending order, and its default release. Read from the engine when called, so a test can
    patch a service's releases. cSNP serves one, its frozen PANTHER 9 data."""
    csnp = panther_engine.csnp.DATA_VERSION
    return [
        ("csnp", (csnp,), csnp),
        ("refmap", panther_engine.refmap.RELEASES, panther_engine.refmap.DEFAULT_RELEASE),
        ("hmmscore", panther_engine.hmmscore.RELEASES, panther_engine.hmmscore.DEFAULT_RELEASE),
        (
            "treegrafter",
            panther_engine.treegrafter.RELEASES,
            panther_engine.treegrafter.DEFAULT_RELEASE,
        ),
    ]


def data_versions() -> list[DataVersion]:
    """One entry for each release of each ported service, as `service_releases` orders them."""
    return [
        DataVersion(service=service, panther=release, default=release == default)
        for service, releases, default in service_releases()
        for release in releases
    ]
