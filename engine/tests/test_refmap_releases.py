"""refmap's PANTHER releases: each pinned release's pins, the served releases among them, the
release every entry point reads, any pinned release taken whether it's served or not, and the
refusal of a release refmap doesn't pin before anything is read or written."""

import json
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest
from refmap_fixtures import Release, make_release, write_manifest

from panther_engine.cli import main
from panther_engine.refmap import (
    DATA_VERSION,
    DEFAULT_RELEASE,
    ORGANISM_CODES,
    PINNED,
    RELEASES,
    RefmapInput,
    check_classification_json,
    check_data,
    classification_json_file,
    classification_mappings,
    map_ids,
    organism_codes,
    organism_genes,
    organism_names,
)
from panther_engine.refmap import data as data_module
from panther_engine.refmap import organisms as organisms_module
from panther_engine.refmap.mapping import classification_file
from panther_engine.refmap.organisms import manifest_path, organisms_path

UNPINNED = "18"


@pytest.fixture
def empty(tmp_path: Path) -> Path:
    folder = tmp_path / "data"
    folder.mkdir()
    return folder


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
    status = main(["refmap", "data", "verify", "--data-dir", str(empty), "--panther", panther])

    # The folder is empty, so the check fails on the release's missing files, not its name.
    assert status == 1
    assert f"missing: refmap/{panther}/" in capsys.readouterr().out
    assert organism_codes(panther)


def test_each_release_has_its_own_pin_files_naming_only_its_folder() -> None:
    for release in PINNED:
        manifest = json.loads(manifest_path(release).read_text())
        assert manifest["version"] == release
        assert all(name.startswith(f"refmap/{release}/") for name in manifest["files"])
        assert organisms_path(release).is_file()
        assert frozenset(organism_names(release)) == organism_codes(release)
        assert frozenset(organism_genes(release)) == organism_codes(release)


def test_the_unnamed_organisms_are_the_default_releases() -> None:
    assert organism_codes() == ORGANISM_CODES == organism_codes(DEFAULT_RELEASE)


def test_without_a_release_a_request_reads_the_default() -> None:
    assert RefmapInput("ENDPU", ("U1G4Q5",)).panther == DEFAULT_RELEASE


# An unpinned release is refused before anything is read


REFUSING: Mapping[str, Callable[[Path | None], object]] = {
    "map_ids": lambda folder: map_ids(RefmapInput("ENDPU", ("U1G4Q5",), UNPINNED), data_dir=folder),
    "classification_mappings": lambda folder: classification_mappings(
        "ENDPU", folder, panther=UNPINNED
    ),
    "check_data": lambda folder: check_data(folder, panther=UNPINNED),
    "check_classification_json": lambda folder: check_classification_json(folder, panther=UNPINNED),
    "classification_file": lambda folder: classification_file("ENDPU", folder, panther=UNPINNED),
    "classification_json_file": lambda folder: classification_json_file(
        "ENDPU", folder, panther=UNPINNED
    ),
    "verify_folder": lambda folder: data_module.verify_folder(folder, panther=UNPINNED),
    "build_classification_json": lambda folder: data_module.build_classification_json(
        folder, ["ENDPU"], panther=UNPINNED
    ),
}


@pytest.mark.parametrize("name", REFUSING)
def test_an_unpinned_release_is_refused_naming_the_releases_before_any_path_is_read(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No data folder at all: reaching for one would raise DataFolderError, and reading a file
    # MissingDataError, so a ValueError shows the release was refused first.
    monkeypatch.delenv("PANTHER_DATA_DIR", raising=False)

    with pytest.raises(ValueError, match=rf"'{UNPINNED}'.*{', '.join(PINNED)}") as raised:
        REFUSING[name](None)

    assert "PANTHER_DATA_DIR" not in str(raised.value)


def test_a_fetch_of_an_unpinned_release_downloads_and_writes_nothing(
    empty: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def download(url: str, target: Path) -> Path:
        pytest.fail(f"downloaded {url}")

    monkeypatch.setattr(data_module, "download", download)

    with pytest.raises(SystemExit) as exited:
        main(["refmap", "data", "fetch", "--data-dir", str(empty), "--panther", UNPINNED])

    assert exited.value.code != 0
    err = capsys.readouterr().err
    assert f"'{UNPINNED}'" in err
    assert all(release in err for release in PINNED)
    assert list(empty.iterdir()) == []


@pytest.mark.parametrize("command", [["map", "--organism", "ENDPU", "U1G4Q5"], ["data", "verify"]])
def test_every_command_refuses_an_unpinned_release(
    command: list[str], empty: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exited:
        main(["refmap", *command, "--data-dir", str(empty), "--panther", UNPINNED])

    assert exited.value.code != 0
    assert f"'{UNPINNED}'" in capsys.readouterr().err


# The release a command acts on


def test_verify_without_a_release_checks_the_default_releases_folder_alone(
    empty: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = main(["refmap", "data", "verify", "--data-dir", str(empty)])

    assert status == 1
    lines = capsys.readouterr().out.splitlines()
    pinned = json.loads(manifest_path(DEFAULT_RELEASE).read_text())["files"]
    assert len(lines) == len(pinned)
    assert all(line.startswith(f"missing: refmap/{DEFAULT_RELEASE}/") for line in lines)


def test_map_without_a_release_reads_the_default_releases_file(
    empty: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = main(["refmap", "map", "--data-dir", str(empty), "--organism", "ENDPU", "U1G4Q5"])

    assert status == 1
    assert f"refmap/{DEFAULT_RELEASE}/panther_classification/ENDPU" in capsys.readouterr().err


def test_the_manifest_pins_a_new_release_under_its_own_folder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    release: Release = make_release(tmp_path / "release")
    out = tmp_path / "pins"
    out.mkdir()

    status = main(
        [
            "refmap",
            "data",
            "manifest",
            str(release.tarball),
            str(release.stats),
            "--tarball-url",
            "https://data.example.org/archive/2026-12-15/panther_classifications.tar.gz",
            "--stats-url",
            "https://data.example.org/archive/2026-12-15/stats",
            "--panther",
            "20",
            "--manifest",
            str(out / "20.json"),
            "--organisms",
            str(out / "20-organisms.json"),
        ]
    )

    assert status == 0
    assert "PANTHER 20" in capsys.readouterr().out
    manifest = json.loads((out / "20.json").read_text())
    assert manifest["version"] == "20"
    assert manifest["release"] == "2026-12-15"
    assert sorted(manifest["files"]) == [
        "refmap/20/panther_classification/ECO57",
        "refmap/20/panther_classification/ENDPU",
        "refmap/20/panther_classification/PEA",
        "refmap/20/stats",
    ]
    assert sorted(path.name for path in out.iterdir()) == ["20-organisms.json", "20.json"]


@pytest.mark.parametrize("value", ["..", "19/../20", "019", "nineteen", ""])
def test_the_manifest_refuses_a_value_that_cant_name_a_release(
    value: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    release = make_release(tmp_path / "release")
    out = tmp_path / "pins"

    with pytest.raises(SystemExit) as exited:
        main(
            [
                "refmap",
                "data",
                "manifest",
                str(release.tarball),
                str(release.stats),
                "--tarball-url",
                "https://data.example.org/t.tar.gz",
                "--stats-url",
                "https://data.example.org/stats",
                "--panther",
                value,
                "--manifest",
                str(out / "x.json"),
                "--organisms",
                str(out / "y.json"),
            ]
        )

    assert exited.value.code != 0
    assert "not a PANTHER release" in capsys.readouterr().err
    assert not out.exists()


def test_a_fetch_refuses_a_manifest_for_another_release(
    tmp_path: Path, empty: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    release = make_release(tmp_path / "release")
    pins = tmp_path / "pins"
    assert write_manifest(release, pins) == 0
    manifest = json.loads((pins / "data.json").read_text())
    manifest["files"] = {
        name.replace(f"refmap/{DEFAULT_RELEASE}/", "refmap/other/"): sha256
        for name, sha256 in manifest["files"].items()
    }
    (pins / "data.json").write_text(json.dumps(manifest))

    status = main(
        [
            "refmap",
            "data",
            "fetch",
            "--data-dir",
            str(empty),
            "--manifest",
            str(pins / "data.json"),
            "--organisms",
            str(pins / "organisms.json"),
            "--tarball",
            str(release.tarball),
            "--stats",
            str(release.stats),
        ]
    )

    assert status == 1
    assert f"outside refmap/{DEFAULT_RELEASE}/" in capsys.readouterr().err
    assert list(empty.iterdir()) == []


# Two releases, each read from its own folder


@pytest.fixture
def two_releases(monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
    """The default release and a made-up second one, `98`, pinned but not served, which maps for
    ENDPU alone."""
    second = "98"
    codes: Mapping[str, frozenset[str]] = {
        **organisms_module._CODES,  # pyright: ignore[reportPrivateUsage]
        second: frozenset({"ENDPU"}),
    }
    names: Mapping[str, Mapping[str, str]] = {
        **organisms_module._NAMES,  # pyright: ignore[reportPrivateUsage]
        second: {"ENDPU": "Endocarpon pusillum"},
    }
    monkeypatch.setattr(organisms_module, "PINNED", (*PINNED, second))
    monkeypatch.setattr(organisms_module, "_CODES", codes)
    monkeypatch.setattr(organisms_module, "_NAMES", names)
    return DEFAULT_RELEASE, second


def test_each_release_maps_from_its_own_file(two_releases: tuple[str, str], empty: Path) -> None:
    first, second = two_releases
    assert second not in RELEASES
    for release, family in ((first, "PTHR11111"), (second, "PTHR22222")):
        path = empty / "refmap" / release / "panther_classification" / "ENDPU"
        path.parent.mkdir(parents=True)
        path.write_bytes(f"U1G4Q5\t{family}\n".encode())

    results = [
        map_ids(RefmapInput("ENDPU", ("U1G4Q5",), release), data_dir=empty).mappings[0].panther_id
        for release in two_releases
    ]

    assert results == ["PTHR11111", "PTHR22222"]
    assert [m.panther_id for m in classification_mappings("ENDPU", empty, panther=second)] == [
        "PTHR22222"
    ]


def test_an_organism_is_checked_against_the_named_releases_list(
    two_releases: tuple[str, str], empty: Path
) -> None:
    _, second = two_releases

    with pytest.raises(ValueError, match=rf"'ECO57' in PANTHER {second}"):
        map_ids(RefmapInput("ECO57", ("Q1",), second), data_dir=empty)


def test_the_data_check_names_the_release_that_is_missing(
    two_releases: tuple[str, str], empty: Path
) -> None:
    _, second = two_releases
    (empty / "refmap" / DEFAULT_RELEASE).mkdir(parents=True)

    with pytest.raises(Exception, match=rf"PANTHER {second}, .*refmap/{second}") as raised:
        check_data(empty, panther=second)

    assert type(raised.value).__name__ == "MissingDataError"
