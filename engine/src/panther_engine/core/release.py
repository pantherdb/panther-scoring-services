"""PANTHER releases, as refmap, hmmscore and treegrafter pin and serve them.

Each of those services publishes:

- `PINNED`, the releases it has pins for, in ascending order: each release with a
  `pins/<release>.json` committed in the service's package. Every entry point and command of the
  engine takes any of them, so a release is fetched, verified and proven before it's served.
- `RELEASES`, the releases it serves, in ascending order: the ones the API offers. Each is pinned.
  A release joins `RELEASES` in the pull request that's deployed with its data.
- `DEFAULT_RELEASE`, one of `RELEASES`: the one a request that names none reads.

A release's data is under `<service>/<release>/` in the data folder. A release is always checked
before it's part of a path.

- `pinned_releases` reads a service's `PINNED` from its `pins/` folder.
- `check_release` checks a release against the ones a service pins, for every command and entry
  point that reads or writes a release's data.
- `release_name` checks only a release's shape, such as `20`, for the commands that pin a release
  that isn't pinned yet.
- `add_release` and `new_release` are the command line's `--panther`.
"""

import argparse
import re
from collections.abc import Sequence
from pathlib import Path

# A release's name, as its folder in the data folder and its pin files are named: its major
# version, such as 19.
RELEASE_NAME = re.compile(r"[1-9][0-9]{0,2}")


def release_name(panther: str) -> str:
    """`panther` if it can name a release, such as `20`: the shape alone, for pinning a new one.
    Raises ValueError for any other value."""
    if not RELEASE_NAME.fullmatch(panther):
        raise ValueError(f"not a PANTHER release, such as 19: {panther!r}")
    return panther


def pinned_releases(pins: Path) -> tuple[str, ...]:
    """The releases pinned in a service's `pins/` folder, in ascending order: each `<release>.json`
    whose name is a release's, such as `20.json`. A release's other pin files, such as
    `20-organisms.json`, don't count."""
    return tuple(
        sorted(
            (path.stem for path in pins.glob("*.json") if RELEASE_NAME.fullmatch(path.stem)),
            key=int,
        )
    )


def check_release(service: str, panther: str, releases: Sequence[str]) -> str:
    """`panther` if it's one of `releases`, the ones `service` pins. Raises ValueError, naming
    them, for any other value."""
    if panther not in releases:
        raise ValueError(
            f"not a PANTHER release {service} pins: {panther!r}; it pins {', '.join(releases)}"
        )
    return panther


def add_release(
    parser: argparse.ArgumentParser, service: str, releases: Sequence[str], default: str
) -> None:
    """`--panther`, one of `releases`, the ones `service` pins: argparse refuses any other value,
    naming them, before the command reads or writes anything."""
    parser.add_argument(
        "--panther",
        choices=releases,
        default=default,
        metavar="RELEASE",
        help=f"the PANTHER release, one of {', '.join(releases)} (default: {default}). Its data "
        f"is under {service}/<release>/ in the data folder",
    )


def new_release(value: str) -> str:
    """argparse's type for a release to pin, which needn't be pinned yet: only its shape is
    checked."""
    try:
        return release_name(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error
