"""treegrafter: places a sequence in a PANTHER family tree, and infers its subfamily and GO terms,
with HMMER3 and EPA-ng.

Reference: EBI's Python treegrafter (https://github.com/ebi-pf-team/treegrafter), at the commit
`engine/pyproject.toml` pins. It is adopted, not ported from the legacy Perl TreeGrafter/
(divergence 1). `score()` is the interface the API calls, `check_data()` its startup check, and
`annotations()` a PANTHER release's active annotation release. `RELEASES` are the PANTHER releases
treegrafter serves, in ascending order, and `DEFAULT_RELEASE` the one a request that names none
reads; each function that reads data takes the release, the default release unless named.
`DATA_VERSION` is the default release, for callers that don't name a release yet
(add-panther-20). Importing the package loads neither EBI's code nor Biopython: they load when a
protein is grafted or a release prepared.
"""

from panther_engine.treegrafter.scoring import (
    DATA_VERSION,
    DEFAULT_RELEASE,
    RELEASES,
    AnnotationRelease,
    TimeLimitError,
    TreegrafterError,
    TreegrafterHit,
    TreegrafterInput,
    TreegrafterResult,
    annotations,
    check_data,
    score,
)

__all__ = [
    "DATA_VERSION",
    "DEFAULT_RELEASE",
    "RELEASES",
    "AnnotationRelease",
    "TimeLimitError",
    "TreegrafterError",
    "TreegrafterHit",
    "TreegrafterInput",
    "TreegrafterResult",
    "annotations",
    "check_data",
    "score",
]
