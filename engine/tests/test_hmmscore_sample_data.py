"""Each release's hmmscore data sample, read with the strict readers and searched with `hmmscan`.
Each test runs on each release, and needs its sample in the data folder."""

import json
import platform
import shutil
from pathlib import Path

import pytest

from panther_engine.core.archive import write_tarball
from panther_engine.core.manifest import checksums, sha256_file
from panther_engine.core.process import run_tool
from panther_engine.hmmscore import data, sample
from panther_engine.hmmscore.library import PREFIX, lines_of, read_model_file, read_names
from panther_engine.hmmscore.survey import survey

GOLDEN = Path(__file__).parent / "golden" / "hmmscore"
EXAMPLE = GOLDEN / "example" / "apoe.fasta"
# The engine image's architectures, by the names platform.machine() gives them. HMMER 3.4's
# hmmscan gives a few different numbers on each, so each has its own committed table.
ARCHITECTURES = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}
# The example's highest-scoring model on each release's full library: 439.0 bits in 19, 482.9 in
# 20 (docs/parity/hmmscore-library-survey.md, "The Sample").
FULL_LIBRARY_BEST = {"19": "PTHR18976.SF2.pir", "20": "PTHR18976.SF2.pir"}
# The checks on families or models that found something in each release's full library
# (docs/parity/hmmscore-library-survey.md). Release 20's names.tab has no ID without a model file.
ONE_SUBFAMILY_CHECKS = ["model-legacy-id", "one-subfamily-copy", "binhmm-not-in-books"]
FULL_LIBRARY_FOUND = {
    "19": ["name-without-model", *ONE_SUBFAMILY_CHECKS],
    "20": ONE_SUBFAMILY_CHECKS,
}


def manifest(panther: str) -> dict[str, object]:
    """A release's sample manifest."""
    return json.loads(data.sample_path(panther).read_text(encoding="utf-8"))


def sample_files(panther: str) -> list[str]:
    """The files a release's sample manifest lists, by path in the data folder."""
    return sorted(checksums(manifest(panther)))


def model_files(panther: str) -> list[str]:
    """A release's sample model files, by path below its folder."""
    folder = f"{data.folder(panther)}/"
    return [name.removeprefix(folder) for name in sample_files(panther) if name.endswith(".hmm")]


def tables(panther: str) -> Path:
    """The folder of a release's committed hmmscan tables: release 19's in GOLDEN, a later one's
    in a folder named for it."""
    return GOLDEN / "sample-hmmscan" if panther == "19" else GOLDEN / panther / "sample-hmmscan"


EACH_RELEASE = [
    pytest.param(
        release, marks=pytest.mark.data("hmmscore", panther=release), id=f"panther-{release}"
    )
    for release in data.PINNED
]
EACH_MODEL_FILE = [
    pytest.param(
        release,
        path,
        marks=pytest.mark.data("hmmscore", panther=release),
        id=f"panther-{release}-{path}",
    )
    for release in data.PINNED
    for path in model_files(release)
]


@pytest.mark.parametrize("panther", EACH_RELEASE)
def test_the_sample_matches_its_manifest(data_dir: Path, panther: str) -> None:
    mismatches = sample.verify_folder(data_dir, panther=panther)

    assert mismatches.missing == ()
    assert mismatches.differing == ()


@pytest.mark.parametrize("panther", EACH_RELEASE)
def test_its_readme_is_the_pinned_librarys(data_dir: Path, panther: str) -> None:
    pin = json.loads(data.manifest_path(panther).read_text(encoding="utf-8"))
    readme = f"{data.folder(panther)}/README"

    assert sha256_file(data_dir / readme) == pin["files"][readme]


@pytest.mark.parametrize("panther", EACH_RELEASE)
def test_every_names_tab_line_reads(data_dir: Path, panther: str) -> None:
    content = (data_dir / data.folder(panther) / "globals" / "names.tab").read_bytes()

    names = read_names(lines_of(content), "names.tab")

    assert {hmm_id.split(":")[0] for hmm_id in names} == set(
        manifest(panther)["families"]  # pyright: ignore[reportArgumentType]
    )


@pytest.mark.parametrize(("panther", "path"), EACH_MODEL_FILE)
def test_every_model_file_reads(data_dir: Path, panther: str, path: str) -> None:
    folder = data_dir / data.folder(panther)

    model = read_model_file(lines_of((folder / path).read_bytes()), path)

    assert model.name.startswith(f"{path.split('/')[1]}.")


@pytest.mark.parametrize("panther", EACH_RELEASE)
def test_surveying_the_sample_finds_every_variant_the_full_library_has(
    data_dir: Path, tmp_path: Path, panther: str
) -> None:
    folder = f"{data.folder(panther)}/"
    files = {
        f"{PREFIX}{name.removeprefix(folder)}": data_dir / name for name in sample_files(panther)
    }
    tarball = tmp_path / "sample.tar.gz"
    write_tarball(tarball, files, compresslevel=1)

    report = survey(tarball)

    found = set(report.found())
    assert [key for key in FULL_LIBRARY_FOUND[panther] if key not in found] == []
    assert sorted(found) == sorted(FULL_LIBRARY_FOUND[panther])


def example_table(data_dir: Path, panther: str, tmp_path: Path) -> str:
    """`hmmscan`'s table for the example against a release's sample, without its `#` lines."""
    program = shutil.which("hmmscan")
    assert program is not None
    table = tmp_path / "apoe.domtblout"
    # No flat binHmm: hmmscan opens binHmm.h3m and the other pressed files beside the name.
    binhmm = data_dir / data.folder(panther) / "globals" / "binHmm"
    args = ["--domtblout", str(table), str(binhmm), str(EXAMPLE)]

    result = run_tool(Path(program), args, timeout=600, stdout=tmp_path / "hmmscan.out")

    assert result.returncode == 0, result.stderr
    lines = table.read_text(encoding="utf-8").splitlines(keepends=True)
    return "".join(line for line in lines if not line.startswith("#"))


@pytest.mark.tools("hmmscan")
@pytest.mark.parametrize("panther", EACH_RELEASE)
def test_hmmscans_table_for_the_example_is_this_architectures(
    data_dir: Path, tmp_path: Path, panther: str
) -> None:
    committed = tables(panther) / ARCHITECTURES[platform.machine()] / "apoe.domtblout"

    assert example_table(data_dir, panther, tmp_path) == committed.read_text(encoding="utf-8")


@pytest.mark.tools("hmmscan")
@pytest.mark.parametrize("panther", EACH_RELEASE)
def test_the_examples_best_hit_is_the_full_librarys(
    data_dir: Path, tmp_path: Path, panther: str
) -> None:
    rows = [line.split() for line in example_table(data_dir, panther, tmp_path).splitlines()]

    best = max(rows, key=lambda row: float(row[7]))

    assert best[0] == FULL_LIBRARY_BEST[panther]
