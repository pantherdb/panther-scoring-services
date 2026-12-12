"""The PANTHER release a scoring input names: its optional `panther` field (openspec
add-panther-20, design.md, decisions 1 and 2).

The releases come from the engine, never from a setting: refmap, hmmscore and treegrafter each
export `RELEASES` and `DEFAULT_RELEASE`, and cSNP has one, its `DATA_VERSION`. A model's field is

    panther: Annotated[str, release_check(...), release_schema(...)] = DEFAULT_RELEASE

The schema states the releases when the app is built, so the committed schema follows the
engine's. The check reads them again on every request, so a test can patch in made-up releases.
A worker process imports this module, so keep its imports light.
"""

from collections.abc import Callable, Sequence
from typing import Any

from pydantic import BeforeValidator, Field


def release_names(releases: Sequence[str]) -> str:
    """`19`, `19 or 20`, `19, 20 or 21`: the releases, for a message."""
    if len(releases) <= 1:
        return "".join(releases)
    return f"{', '.join(releases[:-1])} or {releases[-1]}"


def release_message(service: str, releases: Sequence[str]) -> str:
    """The error for a release `service` doesn't serve. It names the releases it does, and never
    the submitted value."""
    return f"The PANTHER release must be one that {service} serves: {release_names(releases)}."


def release_check(service: str, releases: Callable[[], Sequence[str]]) -> BeforeValidator:
    """Accept a string naming one of `releases()`, read when the input is checked. Refuse anything
    else, a number and null included, with one error that names the releases."""

    def check(value: object) -> str:
        served = tuple(releases())
        if not isinstance(value, str) or value not in served:
            raise ValueError(release_message(service, served))
        return value

    return BeforeValidator(check)


def release_schema(releases: Sequence[str], default: str) -> Any:
    """The field's schema: the releases as Pydantic gives a `Literal`'s, a `const` for one and an
    `enum` for more, and a description naming them and the default."""
    values: dict[str, Any] = (
        {"const": releases[0]} if len(releases) == 1 else {"enum": list(releases)}
    )
    return Field(
        description=(
            f"The PANTHER release whose data the job reads: {release_names(releases)}. "
            f"Left out, it's {default}."
        ),
        json_schema_extra=values,
    )
