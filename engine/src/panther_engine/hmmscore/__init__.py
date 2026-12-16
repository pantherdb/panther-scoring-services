"""hmmscore: scores protein sequences against the PANTHER HMM library, with HMMER3.

Reference: the legacy Perl in pantherScoring/, `scoreAlignXml.cgi` and the `pantherScore.pl` it
runs, at `89ea0ae`. `score()` is the interface the API calls, and `check_data()` its startup
check. `PINNED` are the PANTHER releases hmmscore has pins for, in ascending order, and a request
names any of them in `HmmscoreInput.panther`. `RELEASES` are the ones it serves, which the API
offers, and `DEFAULT_RELEASE` the one a request that names none reads.
"""

from panther_engine.hmmscore.data import DEFAULT_RELEASE, PINNED, RELEASES
from panther_engine.hmmscore.scoring import (
    HmmHit,
    HmmscoreError,
    HmmscoreInput,
    HmmscoreResult,
    TimeLimitError,
    check_data,
    score,
)

__all__ = [
    "DEFAULT_RELEASE",
    "PINNED",
    "RELEASES",
    "HmmHit",
    "HmmscoreError",
    "HmmscoreInput",
    "HmmscoreResult",
    "TimeLimitError",
    "check_data",
    "score",
]
