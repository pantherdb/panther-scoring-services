import json
from pathlib import Path

import pytest

from panther_engine.cli import main
from panther_engine.core.fasta import read_protein
from panther_engine.treegrafter import TreegrafterInput, annotations, check_data, score
from panther_engine.treegrafter import data as treegrafter_data

ENGINE = Path(__file__).parents[1]
FIXTURE = Path(__file__).parent / "fixtures" / "treegrafter"
# The fixture's PANTHER release: tests/fixtures/treegrafter/ is release 19's, so each command names
# 19 whatever the default.
PANTHER = "19"
EXAMPLE = Path(__file__).parent / "golden" / "treegrafter" / "example" / "apoe.fasta"
APOE_GO = (
    "GO:0005543,GO:0008203,GO:0033344,GO:0033700,GO:0034361,GO:0034362,GO:0034364,GO:0042627,"
    "GO:0055090,GO:0060228,GO:0120020,GO:1903561"
)


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Release 19's treegrafter fixture, prepared once, with release 2026-08-28 active."""
    prepared = tmp_path_factory.mktemp("prepared")
    treegrafter_data.install_fixture(FIXTURE, prepared, panther=PANTHER)
    return prepared


def graft(folder: Path, *args: str) -> int:
    return main(["treegrafter", "score", *args, "--panther", PANTHER, "--data-dir", str(folder)])


@pytest.mark.tools("hmmsearch", "epa-ng")
def test_the_example_prints_the_hits_fields(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = graft(folder, str(EXAMPLE))

    out = capsys.readouterr().out
    fields = dict(line.split("\t") for line in out.splitlines())
    assert status == 0
    assert fields == {
        "panther_id": "PTHR18976:SF2",
        "node_id": "AN163",
        "graft_point": "PTN002498710",
        "go_terms": APOE_GO,
        "protein_class": "PC00052",
        "score": "172.6",
        "evalue": "5.7e-47",
        "domain_score": "172.4",
        "domain_evalue": "6.8e-47",
        "hmm_from": "11",
        "hmm_to": "359",
        "ali_from": "1",
        "ali_to": "306",
        "env_from": "1",
        "env_to": "311",
        "annotations": "2026-08-28",
    }


@pytest.mark.tools("hmmsearch", "epa-ng")
def test_json_prints_one_object_with_the_release_and_the_hit(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = graft(folder, str(EXAMPLE), "--json")

    printed = json.loads(capsys.readouterr().out)
    assert status == 0
    assert printed["annotations"] == "2026-08-28"
    assert printed["hit"]["panther_id"] == "PTHR18976:SF2"
    assert printed["hit"]["go_terms"] == APOE_GO.split(",")
    assert printed["hit"]["hmm_from"] == 11


def test_a_refused_sequence_is_an_error_on_standard_error(
    folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fasta = tmp_path / "tilde.fasta"
    fasta.write_text(">tilde\nMKVLW~AALL\n")

    status = graft(folder, str(fasta))

    captured = capsys.readouterr()
    assert status == 1
    assert captured.out == ""
    assert captured.err.startswith("panther-engine treegrafter score: ")


def test_standard_input_is_read_for_a_dash(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stdin", __import__("io").StringIO(">x\nmkvl-aa\n"))

    assert graft(folder, "-") == 1
    assert "'.', '_' and '*'" in capsys.readouterr().err


def test_missing_data_is_an_error_naming_what_s_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert graft(tmp_path, str(EXAMPLE)) == 1
    assert "lacks: famhmm/binHmm" in capsys.readouterr().err


# install-fixture (add-treegrafter-job, task 0.2)


def install_fixture(data_dir: Path, *args: str) -> int:
    command = ["treegrafter", "data", "install-fixture", "--panther", PANTHER]
    return main([*command, "--data-dir", str(data_dir), *args])


def test_install_fixture_installs_the_committed_fixture_from_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # As decision 10 runs it: from engine/, with the default --fixture.
    monkeypatch.chdir(ENGINE)

    status = install_fixture(tmp_path)

    assert status == 0
    check_data(tmp_path, panther=PANTHER)
    assert annotations(tmp_path, panther=PANTHER).date == "2026-08-28"
    assert capsys.readouterr().out.splitlines() == [
        f"installed the test fixture in {tmp_path / 'treegrafter' / PANTHER}",
        "release 2026-08-28 is active; only the fixture's families graft",
    ]


@pytest.mark.tools("hmmsearch", "epa-ng")
def test_an_installed_fixture_grafts_the_example(tmp_path: Path) -> None:
    assert install_fixture(tmp_path, "--fixture", str(FIXTURE)) == 0

    sequence = read_protein(EXAMPLE.read_text("utf-8"))
    result = score(TreegrafterInput(sequence, panther=PANTHER), data_dir=tmp_path)

    assert result.hit is not None
    assert (result.hit.panther_id, result.hit.node_id) == ("PTHR18976:SF2", "AN163")


def test_install_fixture_installs_over_an_installed_fixture(tmp_path: Path) -> None:
    assert install_fixture(tmp_path, "--fixture", str(FIXTURE)) == 0

    assert install_fixture(tmp_path, "--fixture", str(FIXTURE)) == 0
    check_data(tmp_path, panther=PANTHER)


def test_install_fixture_refuses_a_folder_holding_a_fetched_library(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = tmp_path / "treegrafter" / PANTHER
    (library / "famhmm").mkdir(parents=True)
    (library / "library.sha256").write_text("the full library's list\n")
    (library / "famhmm" / "binHmm").write_text("the full library's models\n")

    status = install_fixture(tmp_path, "--fixture", str(FIXTURE))

    captured = capsys.readouterr()
    assert status == 1
    assert captured.out == ""
    assert captured.err.startswith("panther-engine treegrafter data install-fixture: ")
    assert "library.sha256" in captured.err
    assert (library / "famhmm" / "binHmm").read_text() == "the full library's models\n"
    assert sorted(path.name for path in library.iterdir()) == ["famhmm", "library.sha256"]


def test_install_fixture_names_a_fixture_that_isn_t_there(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"

    status = install_fixture(data_dir, "--fixture", str(tmp_path / "nothing"))

    assert status == 1
    assert "has no fixture.json" in capsys.readouterr().err
    assert not data_dir.exists()
