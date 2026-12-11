"""refmap: maps protein IDs, such as UniProt accessions, to PANTHER families.

Reference: RefProteomeMapper's `map_panther.pl`, at `4fc6a09`. `map_ids()` is the interface the API
calls, and `check_data()` its startup check. `classification_mappings()` gives an organism's whole
classification file, and `classification_json_file()` the gzipped JSON of it that `refmap data
build-json` builds, checked by `check_classification_json()`.

`PINNED` are the PANTHER releases refmap has pins for, in ascending order, and each function that
reads data takes any of them, the default release unless named. `RELEASES` are the ones it serves,
which the API offers, and `DEFAULT_RELEASE` the one a request that names none reads.
`organism_codes()` are the organisms it maps for in a release, `organism_names()` their names and
`organism_genes()` their gene counts. `ORGANISM_CODES`,
`ORGANISM_NAMES`, `ORGANISM_GENES` and `DATA_VERSION` are the default release's, for callers that
don't name a release yet (add-panther-20).
Importing the package reads no data, and doesn't load the fetch or parity code.
"""

from panther_engine.refmap.mapping import (
    IdMapping,
    RefmapInput,
    RefmapResult,
    check_classification_json,
    check_data,
    classification_json_file,
    classification_mappings,
    map_ids,
)
from panther_engine.refmap.organisms import (
    DEFAULT_RELEASE,
    ORGANISM_CODES,
    ORGANISM_GENES,
    ORGANISM_NAMES,
    PINNED,
    RELEASES,
    GeneCounts,
    organism_codes,
    organism_genes,
    organism_names,
)

# The default release, as it was named before refmap served more than one. Goes once the API
# names the release (add-panther-20, task 7.1).
DATA_VERSION = DEFAULT_RELEASE

__all__ = [
    "DATA_VERSION",
    "DEFAULT_RELEASE",
    "ORGANISM_CODES",
    "ORGANISM_GENES",
    "ORGANISM_NAMES",
    "PINNED",
    "RELEASES",
    "GeneCounts",
    "IdMapping",
    "RefmapInput",
    "RefmapResult",
    "check_classification_json",
    "check_data",
    "classification_json_file",
    "classification_mappings",
    "map_ids",
    "organism_codes",
    "organism_genes",
    "organism_names",
]
