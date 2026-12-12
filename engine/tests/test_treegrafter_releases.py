"""treegrafter's PANTHER releases: each pinned release's pin file, the served releases among them,
the release every entry point reads, any pinned release taken whether it's served or not, each
release's own annotation releases and active one, and the refusal of a release treegrafter doesn't
pin before anything is read, written or run."""

import io
import json
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import IO, NoReturn

import pytest
from treegrafter_fixtures import (
    annotation_file,
    annotation_lines,
    library_files,
    library_tarball,
    release_readme,
)

from panther_engine.cli import main
from panther_engine.core.data import MissingDataError
from panther_engine.treegrafter import (
    DATA_VERSION,
    DEFAULT_RELEASE,
    PINNED,
    RELEASES,
    TreegrafterInput,
    annotations,
    check_data,
    data,
    parity,
    score,
)
from panther_engine.treegrafter import scoring as scoring_module

UNPINNED = "18"
# A made-up second PANTHER release, pinned but not served, only where a test patches it in.
SECOND = "98"
URL = "https://data.example.org/TreeGrafter/library.tar.gz"
FIRST_DATE, SECOND_DATE = "2026-08-28", "2026-12-12"


@pytest.fixture
def empty(tmp_path: Path) -> Path:
    folder = tmp_path / "data"
    folder.mkdir()
    return folder


def refuse(*args: object, **kwargs: object) -> NoReturn:
    pytest.fail(f"called with {args!r}")


def test_the_releases_are_ascending_and_hold_the_default() -> None:
    assert list(RELEASES) == sorted(RELEASES, key=int)
    assert DEFAULT_RELEASE in RELEASES
    assert DATA_VERSION == DEFAULT_RELEASE


def test_every_served_release_is_pinned() -> None:
    assert list(PINNED) == sorted(PINNED, key=int)
    assert set(RELEASES) <= set(PINNED)


def test_each_release_has_its_own_pin_file_naming_only_its_folder_and_paint_folder() -> None:
    for release in PINNED:
        pinned = json.loads(data.manifest_path(release).read_text())
        assert pinned["version"] == release
        assert pinned["prefix"] == data.default_prefix(release)
        assert all(name.startswith(f"treegrafter/{release}/") for name in pinned["files"])
        for date, annotation in pinned["releases"].items():
            assert annotation["url"] == data.RELEASE_URL.format(panther=release, date=date)


def test_each_served_release_pins_an_annotation_release() -> None:
    # A release's library can be pinned before its first annotation release is published, as
    # 20's was (add-panther-20, task 4.3), but grafting reads one, so a served release pins one.
    for release in RELEASES:
        assert json.loads(data.manifest_path(release).read_text())["releases"]


def test_without_a_release_a_request_reads_the_default() -> None:
    assert TreegrafterInput("MKV").panther == DEFAULT_RELEASE


def test_release_19s_fixture_and_goldens_stay_at_the_top_and_a_later_ones_go_in_a_folder() -> None:
    assert data.fixture_folder("19") == data.FIXTURE
    assert data.fixture_folder("20") == data.FIXTURE / "20"
    assert parity.golden_folder("19") == parity.GOLDEN


# An unpinned release is refused before anything is read, written or run


REFUSING: Mapping[str, Callable[[Path | None], object]] = {
    "score": lambda folder: score(TreegrafterInput("MKV", UNPINNED), data_dir=folder),
    "check_data": lambda folder: check_data(folder, panther=UNPINNED),
    "annotations": lambda folder: annotations(folder, panther=UNPINNED),
    "fetch_library": lambda folder: data.fetch_library(folder, panther=UNPINNED),
    "fetch_release": lambda folder: data.fetch_release(folder, panther=UNPINNED),
    "verify_library": lambda folder: data.verify_library(folder, panther=UNPINNED),
    "verify_folder": lambda folder: data.verify_folder(folder, panther=UNPINNED),
    "install_fixture": lambda folder: data.install_fixture(
        data.FIXTURE, folder or Path("unused"), panther=UNPINNED
    ),
    "build_fixture": lambda folder: data.build_fixture(
        ["PTHR18976"],
        release=FIRST_DATE,
        annotation_file=Path("unused"),
        out=Path("unused"),
        data_dir=folder,
        panther=UNPINNED,
    ),
    "golden_folder": lambda folder: parity.golden_folder(UNPINNED),
}


@pytest.mark.parametrize("name", REFUSING)
def test_an_unpinned_release_is_refused_naming_the_releases_before_anything_else(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No data folder at all: reaching for one would raise DataFolderError, and reading a file
    # MissingDataError, so a ValueError shows the release was refused first.
    monkeypatch.delenv("PANTHER_DATA_DIR", raising=False)
    monkeypatch.setattr(scoring_module.hmmer, "hmmsearch", refuse)
    monkeypatch.setattr(data, "open_https", refuse)

    with pytest.raises(ValueError, match=rf"'{UNPINNED}'.*{', '.join(PINNED)}") as raised:
        REFUSING[name](None)

    assert "PANTHER_DATA_DIR" not in str(raised.value)


@pytest.mark.parametrize(
    "command",
    [
        ["data", "fetch"],
        ["data", "verify"],
        ["data", "install-fixture"],
        ["data", "fixture", "--release", FIRST_DATE, "--annotation-file", "x", "--out", "y", "F"],
        ["score", "-"],
        ["parity", "check"],
        ["parity", "reference"],
    ],
)
def test_every_command_refuses_an_unpinned_release_writing_nothing(
    command: list[str],
    empty: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(data, "open_https", refuse)

    with pytest.raises(SystemExit) as exited:
        main(["treegrafter", *command, "--data-dir", str(empty), "--panther", UNPINNED])

    assert exited.value.code != 0
    err = capsys.readouterr().err
    assert f"'{UNPINNED}'" in err
    assert all(release in err for release in PINNED)
    assert list(empty.iterdir()) == []


# The release a command acts on


def test_verify_without_a_release_checks_the_default_releases_folder_alone(
    empty: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = main(["treegrafter", "data", "verify", "--data-dir", str(empty)])

    assert status == 1
    listed = [
        line.removeprefix("missing: ")
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("missing: ")
    ]
    assert listed == [
        f"treegrafter/{DEFAULT_RELEASE}/annotations/active",
        f"treegrafter/{DEFAULT_RELEASE}/library.sha256",
    ]


def test_the_manifest_pins_a_new_release_under_its_own_folder_and_prefix(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tarball = library_tarball(tmp_path / "library.tgz", library_files(), prefix="PANTHER20.0_data/")
    out = tmp_path / "20.json"

    command = ["treegrafter", "data", "manifest", str(tarball), "--url", URL, "--panther", "20"]

    status = main([*command, "--manifest", str(out)])

    assert status == 0
    assert "PANTHER 20's library" in capsys.readouterr().out
    pinned = json.loads(out.read_text())
    assert pinned["version"] == "20"
    assert pinned["prefix"] == "PANTHER20.0_data/"
    assert list(pinned["files"]) == ["treegrafter/20/library.sha256"]


@pytest.mark.parametrize("value", ["..", "19/../20", "019", "nineteen", ""])
def test_the_manifest_refuses_a_value_that_cant_name_a_release(
    value: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tarball = library_tarball(tmp_path / "library.tgz", library_files())
    out = tmp_path / "pin.json"

    command = ["treegrafter", "data", "manifest", str(tarball), "--url", URL, "--panther", value]

    with pytest.raises(SystemExit) as exited:
        main([*command, "--manifest", str(out)])

    assert exited.value.code != 0
    assert "not a PANTHER release" in capsys.readouterr().err
    assert not out.exists()


def test_a_fetch_refuses_a_pin_for_another_release(tmp_path: Path, empty: Path) -> None:
    prefix = data.default_prefix(SECOND)
    tarball = library_tarball(tmp_path / "library.tgz", library_files(), prefix=prefix)
    pin = tmp_path / "pin.json"
    data.manifest(tarball, url=URL, out=pin, panther=SECOND)

    with pytest.raises(data.TreegrafterDataError, match=rf"outside treegrafter/{DEFAULT_RELEASE}/"):
        data.fetch_library(empty, manifest=pin, tarball=tarball)

    assert list(empty.iterdir()) == []


# Two releases, each with its own library, annotation releases and active one


@dataclass(frozen=True)
class Two:
    """A data folder holding the default release's library and a made-up second one's, each
    with its own pin file pinning one annotation release: FIRST_DATE for the default release,
    every node in SF1, and SECOND_DATE for the second, every node in SF2."""

    folder: Path
    pins: dict[str, Path]
    files: dict[str, Path]
    readmes: dict[str, Path]


@pytest.fixture
def two(tmp_path: Path, empty: Path, monkeypatch: pytest.MonkeyPatch) -> Two:
    monkeypatch.setattr(data, "PINNED", (*PINNED, SECOND))
    monkeypatch.setattr(data, "open_https", refuse)
    pins: dict[str, Path] = {}
    files: dict[str, Path] = {}
    readmes: dict[str, Path] = {}
    for release, date, subfamily, go_release in (
        (DEFAULT_RELEASE, FIRST_DATE, "SF1", "2026-08-05"),
        (SECOND, SECOND_DATE, "SF2", "2026-12-01"),
    ):
        tarball = library_tarball(
            tmp_path / f"{release}.tgz", library_files(), prefix=data.default_prefix(release)
        )
        pins[release] = tmp_path / f"{release}.json"
        data.manifest(tarball, url=URL, out=pins[release], panther=release)
        assert data.fetch_library(empty, panther=release, manifest=pins[release], tarball=tarball)
        files[release] = annotation_file(
            tmp_path / f"{release}.txt.gz", annotation_lines(subfamily=subfamily)
        )
        readmes[release] = tmp_path / f"{release}.README"
        readmes[release].write_bytes(release_readme(go_release))
        data.pin_release(
            date,
            files[release],
            readme=readmes[release],
            data_dir=empty,
            manifest=pins[release],
            panther=release,
        )
    return Two(empty, pins, files, readmes)


def fetch(two: Two, release: str, date: str) -> data.Fetched:
    return data.fetch_release(
        two.folder,
        panther=release,
        manifest=two.pins[release],
        annotations=date,
        annotation_file=two.files[release],
    )


def active_file(two: Two, release: str) -> Path:
    return two.folder / "treegrafter" / release / "annotations" / "active"


def test_each_releases_annotation_releases_are_pinned_under_its_own_paint_folder(
    two: Two,
) -> None:
    second = json.loads(two.pins[SECOND].read_text())["releases"]

    assert list(second) == [SECOND_DATE]
    assert second[SECOND_DATE]["url"] == (
        f"https://data.pantherdb.org/ftp/downloads/paint/{SECOND}.0/{SECOND_DATE}/"
        "PAINT_TreeGrafter_Annotations_TOTAL.txt.gz"
    )


def test_fetching_one_releases_annotations_leaves_the_others_active_release_unchanged(
    two: Two,
) -> None:
    fetch(two, DEFAULT_RELEASE, FIRST_DATE)
    before = active_file(two, DEFAULT_RELEASE).stat()

    fetched = fetch(two, SECOND, SECOND_DATE)

    assert fetched.prepared
    assert active_file(two, SECOND).read_text() == f"{SECOND_DATE}\n"
    assert active_file(two, DEFAULT_RELEASE).read_text() == f"{FIRST_DATE}\n"
    after = active_file(two, DEFAULT_RELEASE).stat()
    assert (after.st_ino, after.st_mtime_ns) == (before.st_ino, before.st_mtime_ns)
    assert sorted(
        p.name for p in (two.folder / "treegrafter" / DEFAULT_RELEASE / "annotations").iterdir()
    ) == [
        FIRST_DATE,
        "active",
    ]


def test_each_release_reads_and_verifies_its_own_active_release(two: Two) -> None:
    fetch(two, DEFAULT_RELEASE, FIRST_DATE)
    fetch(two, SECOND, SECOND_DATE)

    for release, date in ((DEFAULT_RELEASE, FIRST_DATE), (SECOND, SECOND_DATE)):
        assert annotations(two.folder, panther=release, manifest=two.pins[release]).date == date
        check_data(two.folder, panther=release)
        assert data.verify_folder(two.folder, two.pins[release], panther=release).ok


def test_a_date_pinned_for_another_release_is_refused(two: Two) -> None:
    with pytest.raises(data.TreegrafterDataError, match=rf"{SECOND_DATE} isn't pinned for PANTHER"):
        data.fetch_release(two.folder, manifest=two.pins[DEFAULT_RELEASE], annotations=SECOND_DATE)

    assert not active_file(two, DEFAULT_RELEASE).exists()


@pytest.fixture
def current(two: Two, monkeypatch: pytest.MonkeyPatch) -> None:
    """paint/current/ holds the second release's annotation file and README."""
    served = {
        data.CURRENT_URL: two.files[SECOND].read_bytes(),
        data.CURRENT_README_URL: two.readmes[SECOND].read_bytes(),
    }

    @contextmanager
    def stub(url: str) -> Generator[IO[bytes]]:
        if url not in served:
            pytest.fail(f"downloaded {url}")
        yield io.BytesIO(served[url])

    monkeypatch.setattr(data, "open_https", stub)


def test_current_resolves_among_the_releases_own_pins_only(two: Two, current: None) -> None:
    with pytest.raises(data.TreegrafterDataError, match="GO release 2026-12-01"):
        data.fetch_release(two.folder, manifest=two.pins[DEFAULT_RELEASE])
    assert not active_file(two, DEFAULT_RELEASE).exists()

    fetched = data.fetch_release(two.folder, panther=SECOND, manifest=two.pins[SECOND])

    assert (fetched.resolved_current, fetched.date) == (True, SECOND_DATE)
    assert active_file(two, SECOND).read_text() == f"{SECOND_DATE}\n"
    assert not active_file(two, DEFAULT_RELEASE).exists()


def test_the_data_check_names_the_release_that_is_missing(
    two: Two, monkeypatch: pytest.MonkeyPatch
) -> None:
    third = "97"
    monkeypatch.setattr(data, "PINNED", (*data.PINNED, third))

    with pytest.raises(MissingDataError, match=rf"PANTHER {third}, .*treegrafter/{third}"):
        check_data(two.folder, panther=third)
