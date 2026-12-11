"""hmmscore: scores protein sequences against the PANTHER HMM library, with HMMER3.

Reference: the legacy Perl in pantherScoring/, `scoreAlignXml.cgi` and the `pantherScore.pl` it
runs, at `89ea0ae`. `score()` is the interface the API calls, and `check_data()` its startup
check. `RELEASES` are the PANTHER releases hmmscore serves, in ascending order, and
`DEFAULT_RELEASE` the one a request that names none reads; a request names its release in
`HmmscoreInput.panther`. `DATA_VERSION` is the default release, for callers that don't name a
release yet (add-panther-20).
"""

from panther_engine.hmmscore.data import DEFAULT_RELEASE, RELEASES
from panther_engine.hmmscore.scoring import (
    DATA_VERSION,
    HmmHit,
    HmmscoreError,
    HmmscoreInput,
    HmmscoreResult,
    TimeLimitError,
    check_data,
    score,
)

__all__ = [
    "DATA_VERSION",
    "DEFAULT_RELEASE",
    "RELEASES",
    "HmmHit",
    "HmmscoreError",
    "HmmscoreInput",
    "HmmscoreResult",
    "TimeLimitError",
    "check_data",
    "score",
]
