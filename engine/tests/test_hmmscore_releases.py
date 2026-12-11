"""hmmscore's PANTHER releases: each pinned release's pins, the served releases among them, the
release every entry point reads, any pinned release taken whether it's served or not, and the
refusal of a release hmmscore doesn't pin before any tool runs or anything is read or written."""

import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import NoReturn

import pytest
from hmmscore_fixtures import clean_library, library_tarball

from panther_engine.cli import main
from panther_engine.core.data import MissingDataError
from panther_engine.hmmscore import (
    DATA_VERSION,
    DEFAULT_RELEASE,
    PINNED,
    RELEASES,
    HmmscoreInput,
    check_data,
    data,
    parity,
    sample,
    score,
)

UNPINNED = "18"
URL = "https://data.example.org/hmm_scoring/20.0/PANTHER20.0_hmmscoring.tgz"
# What a search needs under hmmscore/<release>/, as check_data looks for it.
LAYOUT = (
    "globals/names.tab",
    "globals/binHmm.h3f",
    "globals/binHmm.h3i",
    "globals/binHmm.h3m",
    "globals/binHmm.h3p",
)
APOE = "MKVLWAALLVTFLAGCQAKVEQAVETEPEPELRQQTEWQSGQRWELALGRFWDYLRWVQTLSEQVQEELLSSQVTQELRALMDETMKELKAYKSELEEQLTPVAEETRARLSKELQAAQARLGADMEDVCGRLVQYRGEVQAMLGQSTEELRVRLASHLRKLRKRLLRDADDLQKRLAVYQAGAREGAERGLSAIRERLGPLVEQGRVRAATVGSLAGQPLQERAQAWGERLRARMEEMGSRTRDRLDEVKEQVAEVRAKLEEQAQQIRLQAEAFQARLKSWFEPLVEDMQRQWAGLVEKVQAAVGTSAAPVPSDNH"  # noqa: E501


@pytest.fixture
def empty(tmp_path: Path) -> Path:
    folder = tmp_path / "data"
    folder.mkdir()
    return folder


def refuse(url: str) -> NoReturn:
    pytest.fail(f"downloaded {url}")


@pytest.fixture
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Any download fails the test."""
    monkeypatch.setattr(data, "open_https", refuse)
    monkeypatch.setattr(sample, "download", refuse)


def test_the_releases_are_ascending_and_hold_the_default() -> None:
    assert list(RELEASES) == sorted(RELEASES, key=int)
    assert DEFAULT_RELEASE in RELEASES
    assert DATA_VERSION == DEFAULT_RELEASE


def test_every_served_release_is_pinned() -> None:
    assert list(PINNED) == sorted(PINNED, key=int)
    assert set(RELEASES) <= set(PINNED)


@pytest.mark.parametrize("panther", PINNED)
def test_every_pinned_release_is_taken_whether_or_not_its_served(
    panther: str, empty: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = main(["hmmscore", "data", "verify", "--data-dir", str(empty), "--panther", panther])

    # The folder is empty, so the check fails on the release's missing files, not its name.
    assert status == 1
    assert f"hmmscore/{panther}/" in capsys.readouterr().out


def test_each_release_has_its_own_pins_naming_only_its_folder() -> None:
    for release in PINNED:
        pin = json.loads(data.manifest_path(release).read_text())
        assert pin["version"] == release
        assert all(name.startswith(f"hmmscore/{release}/") for name in pin["files"])
        listed = json.loads(data.sample_path(release).read_text())["files"]
        assert all(name.startswith(f"hmmscore/{release}/") for name in listed)


def test_without_a_release_a_request_reads_the_default() -> None:
    assert HmmscoreInput("MKV").panther == DEFAULT_RELEASE


# An unpinned release is refused before anything runs or is read


REFUSING: Mapping[str, Callable[[Path | None], object]] = {
    "score": lambda folder: score(HmmscoreInput(APOE, UNPINNED), data_dir=folder),
    "check_data": lambda folder: check_data(folder, panther=UNPINNED),
    "release_folder": lambda folder: data.release_folder(folder, panther=UNPINNED),
    "verify_folder": lambda folder: data.verify_folder(folder, panther=UNPINNED),
    "fetch": lambda folder: data.fetch(folder, panther=UNPINNED),
    "sample.verify_folder": lambda folder: sample.verify_folder(folder, panther=UNPINNED),
    "sample.fetch": lambda folder: sample.fetch(folder, panther=UNPINNED),
    "parity.golden_folder": lambda folder: parity.golden_folder(UNPINNED),
}


@pytest.mark.parametrize("name", REFUSING)
def test_an_unpinned_release_is_refused_naming_the_releases_before_any_path_is_read(
    name: str, monkeypatch: pytest.MonkeyPatch, offline: None
) -> None:
    # No data folder at all: reaching for one would raise DataFolderError, and reading a file
    # MissingDataError, so a ValueError shows the release was refused first.
    monkeypatch.delenv("PANTHER_DATA_DIR", raising=False)

    with pytest.raises(ValueError, match=rf"'{UNPINNED}'.*{', '.join(PINNED)}") as raised:
        REFUSING[name](None)

    assert "PANTHER_DATA_DIR" not in str(raised.value)


def test_scoring_in_an_unpinned_release_runs_no_tool(
    empty: Path,
    make_tool: Callable[[str, str], Path],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # A whole library under hmmscore/18/, and stand-in tools that leave a mark: if the release
    # weren't refused first, the data check would pass and hmmscan would run.
    for name in LAYOUT:
        (empty / "hmmscore" / UNPINNED / name).parent.mkdir(parents=True, exist_ok=True)
        (empty / "hmmscore" / UNPINNED / name).write_bytes(b"")
    (empty / "hmmscore" / UNPINNED / "books").mkdir()
    ran = tmp_path / "ran"
    for tool in ("hmmscan", "hmmsearch"):
        make_tool(tool, f'echo {tool} >> "{ran}"')
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))

    with pytest.raises(ValueError, match=f"'{UNPINNED}'"):
        score(HmmscoreInput(APOE, UNPINNED), data_dir=empty)

    assert not ran.exists()


@pytest.mark.parametrize(
    "command",
    [
        ["data", "fetch"],
        ["data", "verify"],
        ["sample", "fetch"],
        ["sample", "verify"],
        ["parity", "check"],
        ["parity", "reference"],
    ],
)
def test_every_command_refuses_an_unpinned_release_and_writes_nothing(
    command: list[str], empty: Path, offline: None, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exited:
        main(["hmmscore", *command, "--data-dir", str(empty), "--panther", UNPINNED])

    assert exited.value.code != 0
    err = capsys.readouterr().err
    assert f"'{UNPINNED}'" in err
    assert all(release in err for release in PINNED)
    assert list(empty.iterdir()) == []


def test_score_refuses_an_unpinned_release(
    empty: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fasta = tmp_path / "apoe.fasta"
    fasta.write_text(f">apoe\n{APOE}\n")

    with pytest.raises(SystemExit) as exited:
        main(["hmmscore", "score", str(fasta), "--data-dir", str(empty), "--panther", UNPINNED])

    assert exited.value.code != 0
    assert f"'{UNPINNED}'" in capsys.readouterr().err


# The release a command acts on


@pytest.mark.parametrize("command", [["data", "verify"], ["sample", "verify"]])
def test_verify_without_a_release_checks_the_default_releases_folder_alone(
    command: list[str], empty: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = main(["hmmscore", *command, "--data-dir", str(empty)])

    assert status == 1
    named = [
        line.removeprefix("missing: ")
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("missing: hmmscore")
    ]
    assert named
    assert all(name.startswith(f"hmmscore/{DEFAULT_RELEASE}/") for name in named)


def test_score_without_a_release_reads_the_default_releases_library(
    empty: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fasta = tmp_path / "apoe.fasta"
    fasta.write_text(f">apoe\n{APOE}\n")

    status = main(["hmmscore", "score", str(fasta), "--data-dir", str(empty)])

    assert status == 1
    err = capsys.readouterr().err
    assert f"PANTHER {DEFAULT_RELEASE}" in err
    assert f"hmmscore/{DEFAULT_RELEASE}" in err


def test_the_default_releases_goldens_stay_where_they_were() -> None:
    assert parity.golden_folder(DEFAULT_RELEASE) == parity.GOLDEN


# Pinning a new release


def test_the_manifest_pins_a_new_release_under_its_own_folder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tarball = library_tarball(tmp_path / "library.tgz", clean_library())
    out = tmp_path / "20.json"

    status = main(
        [
            "hmmscore",
            "data",
            "manifest",
            str(tarball),
            "--url",
            URL,
            "--panther",
            "20",
            "--manifest",
            str(out),
        ]
    )

    assert status == 0
    assert "PANTHER 20" in capsys.readouterr().out
    pinned = json.loads(out.read_text())
    assert pinned["version"] == "20"
    assert pinned["files"]
    assert all(name.startswith("hmmscore/20/") for name in pinned["files"])
    assert sorted(path.name for path in tmp_path.iterdir()) == ["20.json", "library.tgz"]


@pytest.mark.parametrize("value", ["..", "19/../20", "019", "nineteen", ""])
@pytest.mark.parametrize("command", [["data", "manifest"], ["sample", "build"]])
def test_the_pinning_commands_refuse_a_value_that_cant_name_a_release(
    command: list[str], value: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tarball = library_tarball(tmp_path / "library.tgz", clean_library())
    out = tmp_path / "out"
    extra = (
        ["--url", URL, "--manifest", str(out / "x.json")]
        if command[0] == "data"
        else ["--families", str(tmp_path / "f.txt"), "--tag", "t", "--out", str(out / "t.tgz")]
    )

    with pytest.raises(SystemExit) as exited:
        main(["hmmscore", *command, str(tarball), *extra, "--panther", value])

    assert exited.value.code != 0
    assert "not a PANTHER release" in capsys.readouterr().err
    assert not out.exists()


def test_a_fetch_refuses_a_pin_for_another_release(
    tmp_path: Path, empty: Path, offline: None, capsys: pytest.CaptureFixture[str]
) -> None:
    tarball = library_tarball(tmp_path / "library.tgz", clean_library())
    pin = tmp_path / "pin.json"
    assert (
        main(["hmmscore", "data", "manifest", str(tarball), "--url", URL, "--manifest", str(pin)])
        == 0
    )
    pinned = json.loads(pin.read_text())
    pinned["files"] = {
        name.replace(f"hmmscore/{DEFAULT_RELEASE}/", "hmmscore/other/"): sha256
        for name, sha256 in pinned["files"].items()
    }
    pin.write_text(json.dumps(pinned))

    status = main(
        [
            "hmmscore",
            "data",
            "fetch",
            "--data-dir",
            str(empty),
            "--manifest",
            str(pin),
            "--tarball",
            str(tarball),
        ]
    )

    assert status == 1
    assert f"outside hmmscore/{DEFAULT_RELEASE}/" in capsys.readouterr().err
    assert list(empty.iterdir()) == []


def test_a_sample_manifest_for_another_release_is_refused(tmp_path: Path, empty: Path) -> None:
    manifest = tmp_path / "sample.json"
    manifest.write_text(json.dumps({"files": {"hmmscore/other/README": "0" * 64}}))

    with pytest.raises(data.HmmscoreDataError, match=f"outside hmmscore/{DEFAULT_RELEASE}/"):
        sample.verify_folder(empty, manifest)


# Two releases, each read from its own folder


@pytest.fixture
def second(monkeypatch: pytest.MonkeyPatch) -> str:
    """A made-up second release, `98`, pinned beside the default but not served."""
    monkeypatch.setattr(data, "PINNED", (*PINNED, "98"))
    return "98"


def test_the_data_check_names_the_release_that_is_missing(second: str, empty: Path) -> None:
    for name in LAYOUT:
        (empty / "hmmscore" / DEFAULT_RELEASE / name).parent.mkdir(parents=True, exist_ok=True)
        (empty / "hmmscore" / DEFAULT_RELEASE / name).write_bytes(b"")
    (empty / "hmmscore" / DEFAULT_RELEASE / "books").mkdir()
    check_data(empty, panther=DEFAULT_RELEASE)

    with pytest.raises(MissingDataError, match=rf"PANTHER {second}, .*hmmscore/{second}"):
        check_data(empty, panther=second)
    with pytest.raises(MissingDataError, match=rf"hmmscore/{second}"):
        score(HmmscoreInput(APOE, second), data_dir=empty)


def test_a_later_releases_goldens_are_in_a_folder_named_for_it(second: str) -> None:
    assert parity.golden_folder(second) == Path("tests/golden/hmmscore") / second / "parity"
