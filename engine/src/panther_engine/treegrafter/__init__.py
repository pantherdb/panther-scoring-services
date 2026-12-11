"""treegrafter: places a sequence in a PANTHER family tree, and infers its subfamily and GO terms,
with HMMER3 and EPA-ng.

Reference: EBI's Python treegrafter (https://github.com/ebi-pf-team/treegrafter), at the commit
`engine/pyproject.toml` pins. It is adopted, not ported from the legacy Perl TreeGrafter/
(divergence 1). `score()` is the interface the API calls, `check_data()` its startup check, and
`annotations()` a PANTHER release's active annotation release. `PINNED` are the PANTHER releases
treegrafter has pins for, in ascending order, and each function that reads data takes any of them,
the default release unless named. `RELEASES` are the ones it serves, which the API offers, and
`DEFAULT_RELEASE` the one a request that names none reads.
`DATA_VERSION` is the default release, for callers that don't name a release yet
(add-panther-20). Importing the package loads neither EBI's code nor Biopython: they load when a
protein is grafted or a release prepared.
"""

from panther_engine.treegrafter.scoring import (
    DATA_VERSION,
    DEFAULT_RELEASE,
    PINNED,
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
    "PINNED",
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
