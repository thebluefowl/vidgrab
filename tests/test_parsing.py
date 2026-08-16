"""The input parsers.

These sit between free text a user typed and a download that has already
started, so a wrong answer here surfaces minutes later as a mangled clip rather
than as a message.
"""

import pytest

from vidgrab import core


@pytest.mark.parametrize(
    "text,seconds",
    [
        ("", 0),
        ("90", 90),
        ("1:30", 90),
        ("01:02:03", 3723),
        ("1:30.5", 90.5),
        ("  2:00  ", 120),
        ("0:00", 0),
    ],
)
def test_parse_timestamp(text, seconds):
    assert core.parse_timestamp(text) == pytest.approx(seconds)


@pytest.mark.parametrize("bad", ["1:2:3:4", "abc", "1:xx"])
def test_parse_timestamp_rejects_nonsense(bad):
    with pytest.raises(ValueError):
        core.parse_timestamp(bad)


def test_parse_section_range():
    assert core.parse_section("1:30-4:00") == (90.0, 240.0)


def test_parse_section_open_ended():
    assert core.parse_section("1:30-") == (90.0, None)


def test_parse_section_tolerates_the_yt_dlp_star():
    assert core.parse_section("*1:30-4:00") == (90.0, 240.0)


def test_parse_section_needs_a_range():
    with pytest.raises(ValueError, match="START-END"):
        core.parse_section("1:30")


def test_parse_section_rejects_a_backwards_range():
    # Caught here rather than after the download has already run.
    with pytest.raises(ValueError, match="must be after"):
        core.parse_section("4:00-1:30")


@pytest.mark.parametrize(
    "text,size",
    [("", 0), ("1024", 1024), ("1K", 1024), ("10M", 10 * 1024**2), ("2G", 2 * 1024**3)],
)
def test_parse_size(text, size):
    from vidgrab.server import _parse_size

    assert _parse_size(text) == size


def test_selector_prefers_the_preset():
    assert core.Options(fmt="720p").selector() == core.PRESETS["720p"]


def test_selector_passes_an_unknown_value_straight_through():
    # A raw yt-dlp selector or a bare format_id is the user asking for something
    # specific, so it must not be rewritten.
    raw = "bestvideo[vcodec^=av01]+bestaudio"
    assert core.Options(fmt=raw).selector() == raw


def test_audio_only_overrides_the_preset():
    assert core.Options(fmt="1080p", audio_only=True).selector() == core.PRESETS["audio"]
