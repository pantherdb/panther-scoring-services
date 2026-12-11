"""The releases a service pins, read from its `pins/` folder, and the check against them."""

from pathlib import Path

import pytest

from panther_engine.core import release


def test_the_pinned_releases_are_each_release_json_in_ascending_order(tmp_path: Path) -> None:
    for name in ("20.json", "9.json", "19.json", "19-organisms.json", "20-sample.json"):
        (tmp_path / name).write_text("{}")
    (tmp_path / "README.md").write_text("")
    (tmp_path / "019.json").write_text("{}")

    assert release.pinned_releases(tmp_path) == ("9", "19", "20")


def test_a_folder_without_pins_pins_nothing(tmp_path: Path) -> None:
    assert release.pinned_releases(tmp_path) == ()


def test_a_release_that_isnt_pinned_is_refused_naming_the_pinned_ones() -> None:
    assert release.check_release("refmap", "20", ("19", "20")) == "20"

    with pytest.raises(ValueError, match=r"refmap pins: '21'; it pins 19, 20"):
        release.check_release("refmap", "21", ("19", "20"))
