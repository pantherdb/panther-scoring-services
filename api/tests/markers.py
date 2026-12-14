"""The `tools` and `data` markers, as the engine's tests have them (engine/tests/conftest.py).

A test marked `tools("blastp")` runs `blastp`, one marked `data("csnp")` reads the cSNP data
sample, one marked `data("refmap")` the refmap data, and one marked `data("hmmscore")` the
hmmscore data sample. A `data` marker reads the release `panther=` names, as
`data("refmap", panther="20")`, or else the one `DATA_RELEASES` names. Each is skipped where what
it needs is missing, and fails instead where it's required: `PANTHER_REQUIRE_TOOLS=1`,
`PANTHER_REQUIRE_DATA=1`. conftest.py applies them.

An HMMER program counts only at the image's version, as in the engine's tests (`other_hmmer`):
the hmmscore goldens are the image's HMMER's, and HMMER 3.1b2 can't read the sample's presses, so
another version on PATH is a skip, not a failure (openspec wire-hmmscore, design.md, decision 7).
EPA-ng counts only at the image's version too, since the treegrafter goldens are its placements
(openspec add-treegrafter-job, task 2.1).
"""

import os
import shutil
from pathlib import Path

import pytest
from panther_engine.core.manifest import checksums, read_manifest
from panther_engine.core.tools import TOOLS, report
from panther_engine.csnp import sample
from panther_engine.hmmscore import data as hmmscore_data
from panther_engine.hmmscore.sample import HMMER_VERSION, SampleError, hmmer_version
from panther_engine.refmap import organisms as refmap_organisms

REPO_ROOT = Path(__file__).resolve().parents[2]
# The release a `data` marker without `panther=` reads, for each service: named here, not taken
# from each service's DEFAULT_RELEASE, so a test reads the same data when the default moves on.
DATA_RELEASES = {"csnp": "9", "hmmscore": "19", "refmap": "19"}
# The HMMER programs, which count only at the image's version.
HMMER_PROGRAMS = frozenset({"hmmscan", "hmmsearch"})
# The image's EPA-ng, as engine/tools-env/epa-ng-*.lock pins it. The engine doesn't export it, so
# test_markers.py checks it against the lock.
EPA_NG_VERSION = "0.3.8"
EPA_NG = next(tool for tool in TOOLS if tool.name == "epa-ng")


def data_folder() -> Path:
    """`PANTHER_DATA_DIR`, or the repository's `.data/` where it isn't set."""
    return Path(os.environ.get("PANTHER_DATA_DIR") or REPO_ROOT / ".data")


def data_manifest(service: str, release: str) -> Path:
    """The manifest that lists a service's data files in a release: the cSNP and hmmscore data
    samples, and refmap's whole release."""
    if service == "csnp" and release == sample.VERSION:
        return sample.MANIFEST
    if service == "hmmscore":
        return hmmscore_data.sample_path(release)
    if service == "refmap":
        return refmap_organisms.manifest_path(release)
    raise ValueError(f"no {service} data for PANTHER {release}")


def marked_data(item: pytest.Item) -> list[tuple[str, str]]:
    """Each service the test's `data` markers name, with the release: `panther=`, or the one in
    DATA_RELEASES."""
    return [
        (str(name), str(marker.kwargs.get("panther", DATA_RELEASES.get(str(name), ""))))
        for marker in item.iter_markers("data")
        for name in marker.args
    ]


def other_hmmer(name: str) -> str | None:
    """What was found, for an HMMER program on PATH at another version than the image's."""
    found = shutil.which(name)
    if name not in HMMER_PROGRAMS or found is None:
        return None
    try:
        version = hmmer_version(Path(found).absolute())
    except SampleError:
        version = None
    if version == HMMER_VERSION:
        return None
    return f"{name} {HMMER_VERSION}, found HMMER {version} at {found}"


def other_epa_ng(name: str) -> str | None:
    """What was found, for EPA-ng on PATH at another version than the image's."""
    if name != EPA_NG.name:
        return None
    found = report(EPA_NG)
    if found.path is None or found.version == EPA_NG_VERSION:
        return None
    return f"epa-ng {EPA_NG_VERSION}, found EPA-ng {found.version} at {found.path}"


def missing_tools(item: pytest.Item) -> list[str]:
    """What the test's `tools` markers name that it can't use: programs that aren't on PATH, and
    HMMER programs and EPA-ng at another version than the image's."""
    names = [str(name) for marker in item.iter_markers("tools") for name in marker.args]
    absent = [name for name in names if shutil.which(name) is None]
    problems = [f"{', '.join(absent)}, not found on PATH"] if absent else []
    return problems + [
        found for name in names if (found := other_hmmer(name) or other_epa_ng(name)) is not None
    ]


def missing_data(item: pytest.Item) -> list[str]:
    """The data the test's `data` markers name whose files aren't all there, such as `the refmap
    data for PANTHER 20`.

    Only presence is checked: the engine's tests hash every file against the manifest.
    """
    folder = data_folder()
    return [
        f"the {service} data for PANTHER {release}"
        for service, release in marked_data(item)
        if not all(
            (folder / path).is_file()
            for path in checksums(read_manifest(data_manifest(service, release)))
        )
    ]


def tools_required() -> bool:
    return os.environ.get("PANTHER_REQUIRE_TOOLS") == "1"


def data_required() -> bool:
    return os.environ.get("PANTHER_REQUIRE_DATA") == "1"


def skip_if_missing(item: pytest.Item) -> None:
    """At setup: skip a test whose tools or data are missing, unless they're required."""
    missing = missing_tools(item)
    if missing and not tools_required():
        pytest.skip(f"needs {'; '.join(missing)}")
    missing = missing_data(item)
    if missing and not data_required():
        pytest.skip(
            f"needs {', '.join(missing)}, not found in {data_folder()} "
            "(set PANTHER_DATA_DIR, or fetch it: docs/testing/api.md)"
        )


def fail_if_missing(item: pytest.Item) -> None:
    """When the test is called: fail it if what's required is missing. Failing here, not in
    setup, reports the test as failed rather than as an error."""
    missing = missing_tools(item)
    if missing and tools_required():
        pytest.fail(f"needs {'; '.join(missing)} (PANTHER_REQUIRE_TOOLS=1)", pytrace=False)
    missing = missing_data(item)
    if missing and data_required():
        pytest.fail(
            f"needs {', '.join(missing)}, not found in {data_folder()} (PANTHER_REQUIRE_DATA=1)",
            pytrace=False,
        )
