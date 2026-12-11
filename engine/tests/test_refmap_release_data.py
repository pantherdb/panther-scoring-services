"""Each pinned refmap release in the data folder. Each test runs on each release, and needs its
data."""

import gzip
import json
import shutil
from pathlib import Path

import pytest
from refmap_fixtures import EACH_RELEASE

from panther_engine.core.manifest import checksums, read_manifest, verify
from panther_engine.refmap import (
    classification_json_file,
    classification_mappings,
    organism_codes,
    organism_genes,
)
from panther_engine.refmap.data import build_classification_json, code_problems, read_stats
from panther_engine.refmap.mapping import classification_file, release_folder, render
from panther_engine.refmap.organisms import (
    GeneCounts,
    Organism,
    code_of,
    manifest_path,
    organisms_of,
)

# How many organisms each release maps for.
ORGANISM_COUNTS = {"19": 1533, "20": 1457}

pytestmark = pytest.mark.parametrize("panther", EACH_RELEASE)


def test_every_file_matches_the_manifest(data_dir: Path, panther: str) -> None:
    mismatches = verify(data_dir, checksums(read_manifest(manifest_path(panther))))

    assert mismatches.missing == ()
    assert mismatches.differing == ()


def test_the_organism_list_is_the_one_the_data_folders_stats_gives(
    data_dir: Path, panther: str
) -> None:
    entries, problems = read_stats(release_folder(data_dir, panther=panther) / "stats")

    assert problems == []
    assert code_problems(entries) == []
    generated = tuple(
        Organism(
            code_of(entry.long_name),
            entry.long_name,
            GeneCounts(entry.genes, entry.genes_with_panther_id),
        )
        for entry in sorted(entries, key=lambda entry: entry.long_name)
    )
    assert generated == organisms_of(panther)
    assert len(organism_codes(panther)) == len(entries) == ORGANISM_COUNTS[panther]


def test_every_organisms_mappings_rebuild_its_published_file(data_dir: Path, panther: str) -> None:
    """`classification_mappings`, written back with `render`, one a line, is each organism's
    file byte for byte, with `stats`'s counts: the whole file the PANTHER website read from
    data.pantherdb.org, which the API's classification endpoint now sends."""
    genes = organism_genes(panther)
    for code in sorted(organism_codes(panther)):
        mappings = list(classification_mappings(code, data_dir, panther=panther))
        rebuilt = "".join(render(item) + "\n" for item in mappings)
        published = classification_file(code, data_dir, panther=panther).read_bytes()
        assert rebuilt.encode("latin-1") == published, code
        assert len(mappings) == genes[code].genes, code
        with_id = sum(item.panther_id is not None for item in mappings)
        assert with_id == genes[code].genes_with_panther_id, code


@pytest.mark.parametrize("code", ["ENDPU", "ABSGL", "ARAVE"])
def test_the_built_json_holds_the_mappings(
    data_dir: Path, tmp_path: Path, code: str, panther: str
) -> None:
    """The JSON `build-json` writes, for the smallest example, the website's example and the
    largest organism, built in a copy so the data folder is only read."""
    copy = classification_file(code, tmp_path, panther=panther)
    copy.parent.mkdir(parents=True)
    shutil.copyfile(classification_file(code, data_dir, panther=panther), copy)

    build_classification_json(tmp_path, [code], panther=panther)

    built_file = classification_json_file(code, tmp_path, panther=panther)
    built = json.loads(gzip.decompress(built_file.read_bytes()))
    assert built == {
        "organism": code,
        "mappings": [
            {"id": item.id, "panther_id": item.panther_id}
            for item in classification_mappings(code, data_dir, panther=panther)
        ],
    }
