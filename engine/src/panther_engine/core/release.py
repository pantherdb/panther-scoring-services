"""PANTHER releases, as refmap, hmmscore and treegrafter serve them.

Each of those services publishes `RELEASES`, the releases it serves, in ascending order, and
`DEFAULT_RELEASE`, the one a request that names none reads. A release's data is under
`<service>/<release>/` in the data folder, and its pins are committed in the service's `pins/`.
A release is always checked before it's part of a path.

- `check_release` checks a release against the ones a service serves, for every command and entry
  point that reads or writes a release's data.
- `release_name` checks only a release's shape, such as `20`, for the commands that pin a release
  that isn't served yet.
- `add_release` and `new_release` are the command line's `--panther`.
"""

import argparse
import re
from collections.abc import Sequence

# A release's name, as its folder in the data folder and its pin files are named: its major
# version, such as 19.
RELEASE_NAME = re.compile(r"[1-9][0-9]{0,2}")


def release_name(panther: str) -> str:
    """`panther` if it can name a release, such as `20`: the shape alone, for pinning a new one.
    Raises ValueError for any other value."""
    if not RELEASE_NAME.fullmatch(panther):
        raise ValueError(f"not a PANTHER release, such as 19: {panther!r}")
    return panther


def check_release(service: str, panther: str, releases: Sequence[str]) -> str:
    """`panther` if it's one of `releases`, the ones `service` serves. Raises ValueError, naming
    them, for any other value."""
    if panther not in releases:
        raise ValueError(
            f"not a PANTHER release {service} serves: {panther!r}; it serves {', '.join(releases)}"
        )
    return panther


def add_release(
    parser: argparse.ArgumentParser, service: str, releases: Sequence[str], default: str
) -> None:
    """`--panther`, one of `releases`: argparse refuses any other value, naming them, before the
    command reads or writes anything."""
    parser.add_argument(
        "--panther",
        choices=releases,
        default=default,
        metavar="RELEASE",
        help=f"the PANTHER release, one of {', '.join(releases)} (default: {default}). Its data "
        f"is under {service}/<release>/ in the data folder",
    )


def new_release(value: str) -> str:
    """argparse's type for a release to pin, which needn't be served yet: only its shape is
    checked."""
    try:
        return release_name(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error
