"""The `tools` marker counts an HMMER program and EPA-ng only at the image's version (markers.py;
openspec wire-hmmscore, design.md, decision 7; add-treegrafter-job, task 2.1), with stand-in
programs that report a version. The `data` marker reads the release it names (add-panther-20,
design.md, decision 10)."""

import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from markers import (
    EPA_NG_VERSION,
    REPO_ROOT,
    data_manifest,
    fail_if_missing,
    missing_data,
    missing_tools,
    skip_if_missing,
)
from panther_engine.core.manifest import checksums, read_manifest
from panther_engine.hmmscore.sample import HMMER_VERSION


class Marked:
    """Stands in for a test item, with the markers it was given."""

    def __init__(self, *marks: pytest.MarkDecorator) -> None:
        self._marks = [mark.mark for mark in marks]

    def iter_markers(self, name: str) -> Iterator[pytest.Mark]:
        return (mark for mark in self._marks if mark.name == name)


def item(*marks: pytest.MarkDecorator) -> pytest.Item:
    # Only iter_markers is read.
    return Marked(*marks)  # pyright: ignore[reportReturnType]


@pytest.fixture
def on_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[str, str], None]:
    """Puts a program on PATH, alone, that prints `-h`'s first line as an HMMER of `version`, or,
    for `epa-ng`, `--version`'s line as an EPA-ng of `version`. Tools aren't required unless a
    test says so, whatever the run sets, as in the image."""
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.delenv("PANTHER_REQUIRE_TOOLS", raising=False)

    def write(name: str, version: str) -> None:
        line = (
            f"EPA-ng v{version}"
            if name == "epa-ng"
            else f"# HMMER {version} (Aug 2023); http://hmmer.org/"
        )
        if sys.platform == "win32":
            (tmp_path / f"{name}.cmd").write_text(f"@echo {line}\r\n", encoding="ascii")
        else:
            program = tmp_path / name
            program.write_text(f"#!/bin/sh\necho '{line}'\n", encoding="ascii")
            program.chmod(0o755)

    return write


def test_the_images_hmmer_counts(on_path: Callable[[str, str], None]) -> None:
    on_path("hmmscan", HMMER_VERSION)
    on_path("hmmsearch", HMMER_VERSION)

    assert missing_tools(item(pytest.mark.tools("hmmscan", "hmmsearch"))) == []


def test_another_hmmer_is_missing_naming_what_was_found(
    on_path: Callable[[str, str], None],
) -> None:
    on_path("hmmscan", "3.3")
    on_path("hmmsearch", HMMER_VERSION)

    [problem] = missing_tools(item(pytest.mark.tools("hmmscan", "hmmsearch")))

    assert problem.startswith(f"hmmscan {HMMER_VERSION}, found HMMER 3.3 at ")


def test_a_program_not_on_path_is_missing(on_path: Callable[[str, str], None]) -> None:
    on_path("hmmscan", HMMER_VERSION)

    assert missing_tools(item(pytest.mark.tools("hmmscan", "hmmsearch"))) == [
        "hmmsearch, not found on PATH"
    ]


def test_another_hmmer_skips_the_test(on_path: Callable[[str, str], None]) -> None:
    on_path("hmmscan", "3.1b2")

    with pytest.raises(pytest.skip.Exception, match=re.escape("found HMMER 3.1b2")):
        skip_if_missing(item(pytest.mark.tools("hmmscan")))


def test_another_hmmer_fails_the_test_where_tools_are_required(
    on_path: Callable[[str, str], None], monkeypatch: pytest.MonkeyPatch
) -> None:
    on_path("hmmscan", "3.3")
    monkeypatch.setenv("PANTHER_REQUIRE_TOOLS", "1")

    skip_if_missing(item(pytest.mark.tools("hmmscan")))
    with pytest.raises(pytest.fail.Exception, match=re.escape("found HMMER 3.3")):
        fail_if_missing(item(pytest.mark.tools("hmmscan")))


def test_only_hmmer_programs_have_their_version_checked(
    on_path: Callable[[str, str], None],
) -> None:
    # A blastp that reports itself as an old HMMER still counts: only presence is checked.
    on_path("blastp", "3.1b2")

    assert missing_tools(item(pytest.mark.tools("blastp"))) == []


def test_the_images_epa_ng_counts(on_path: Callable[[str, str], None]) -> None:
    on_path("hmmsearch", HMMER_VERSION)
    on_path("epa-ng", EPA_NG_VERSION)

    assert missing_tools(item(pytest.mark.tools("hmmsearch", "epa-ng"))) == []


def test_another_epa_ng_is_missing_naming_what_was_found(
    on_path: Callable[[str, str], None],
) -> None:
    on_path("hmmsearch", HMMER_VERSION)
    on_path("epa-ng", "0.3.6")

    [problem] = missing_tools(item(pytest.mark.tools("hmmsearch", "epa-ng")))

    assert problem.startswith(f"epa-ng {EPA_NG_VERSION}, found EPA-ng 0.3.6 at ")


def test_another_epa_ng_skips_the_test(on_path: Callable[[str, str], None]) -> None:
    on_path("epa-ng", "0.3.6")

    with pytest.raises(pytest.skip.Exception, match=re.escape("found EPA-ng 0.3.6")):
        skip_if_missing(item(pytest.mark.tools("epa-ng")))


def test_epa_ng_not_on_path_is_missing(on_path: Callable[[str, str], None]) -> None:
    on_path("hmmsearch", HMMER_VERSION)

    assert missing_tools(item(pytest.mark.tools("hmmsearch", "epa-ng"))) == [
        "epa-ng, not found on PATH"
    ]


@pytest.mark.parametrize("platform", ["linux-64", "linux-aarch64"])
def test_the_epa_ng_version_is_the_images(platform: str) -> None:
    # The engine's lock for the image's tools names it on its first line.
    lock = REPO_ROOT / "engine" / "tools-env" / f"epa-ng-{platform}.lock"
    if not lock.is_file():
        pytest.skip(f"needs {lock}")

    first = lock.read_text(encoding="utf-8").splitlines()[0]

    assert first.startswith(f"# EPA-ng {EPA_NG_VERSION} ")


# The `data` marker, by release.


@pytest.fixture
def empty_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """`PANTHER_DATA_DIR` names an empty folder, and the data isn't required."""
    monkeypatch.setenv("PANTHER_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("PANTHER_REQUIRE_DATA", raising=False)
    return tmp_path


def write_release(folder: Path, service: str, release: str) -> None:
    """Every file the release's manifest lists, empty: the marker checks only that each is there."""
    for path in checksums(read_manifest(data_manifest(service, release))):
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).touch()


@pytest.mark.parametrize("service", ["refmap", "hmmscore"])
def test_a_data_marker_names_the_release_it_misses(empty_data: Path, service: str) -> None:
    assert missing_data(item(pytest.mark.data(service, panther="20"))) == [
        f"the {service} data for PANTHER 20"
    ]


@pytest.mark.parametrize("service", ["refmap", "hmmscore"])
def test_a_data_marker_reads_only_its_own_release(empty_data: Path, service: str) -> None:
    write_release(empty_data, service, "20")

    assert missing_data(item(pytest.mark.data(service, panther="20"))) == []
    # Without `panther=`, the marker reads 19, whatever the default.
    assert missing_data(item(pytest.mark.data(service))) == [f"the {service} data for PANTHER 19"]


def test_a_missing_release_skips_the_test_naming_it(empty_data: Path) -> None:
    with pytest.raises(pytest.skip.Exception, match="the hmmscore data for PANTHER 20"):
        skip_if_missing(item(pytest.mark.data("hmmscore", panther="20")))
