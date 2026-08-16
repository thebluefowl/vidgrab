"""App preferences.

Two of the bugs this file guards against were real: an unusable value used to
reset an unrelated preference to its default, and a rejected download folder was
written to disk before it was validated, so it came back at the next launch.
"""

import json

import pytest

from vidgrab import settings


def test_defaults_round_trip(tmp_path):
    stored = settings.save(dict(settings.DEFAULTS))
    assert stored == settings.DEFAULTS
    assert settings.load() == settings.DEFAULTS


def test_load_survives_a_corrupt_file():
    # Hand-editable file read at launch: a bad one must not stop the app.
    with open(settings.SETTINGS_FILE, "w") as fh:
        fh.write("{not json")
    assert settings.load() == settings.DEFAULTS


def test_load_survives_a_file_that_is_not_an_object():
    with open(settings.SETTINGS_FILE, "w") as fh:
        json.dump([1, 2, 3], fh)
    assert settings.load() == settings.DEFAULTS


def test_unknown_theme_falls_back():
    assert settings.clean({"theme": "neon"})["theme"] == "auto"


def test_a_bad_value_keeps_what_is_already_in_force():
    """The regression: 'banana' used to reset workers to the default of 3."""
    current = {**settings.DEFAULTS, "workers": 6}
    assert settings.clean({"workers": "banana"}, base=current)["workers"] == 6


def test_a_bad_value_keeps_an_unrelated_preference_too():
    current = {**settings.DEFAULTS, "theme": "dark", "workers": 6}
    got = settings.clean({"workers": "banana"}, base=current)
    assert got["theme"] == "dark"


@pytest.mark.parametrize("given,expected", [(0, 1), (-4, 1), (999, 8), (5, 5)])
def test_workers_is_clamped(given, expected):
    assert settings.clean({"workers": given})["workers"] == expected


def test_unknown_keys_are_dropped():
    assert "nonsense" not in settings.clean({"nonsense": True})


def test_out_dir_falls_back_to_the_default_when_blank():
    from vidgrab.core import DEFAULT_DIR

    assert settings.out_dir({**settings.DEFAULTS, "out_dir": ""}) == DEFAULT_DIR


def test_out_dir_expands_a_tilde():
    got = settings.out_dir({**settings.DEFAULTS, "out_dir": "~/Videos"})
    assert "~" not in got and got.endswith("Videos")
