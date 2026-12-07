"""Tests for title detection helpers."""

from reel_analyzer.titles import title_blocks, track


def test_joins_stacked_lines_and_drops_watermarks():
    lines = [
        ("ham", 0.3, 0.47, 0.7, 0.50),
        ("dono", 0.45, 0.505, 0.55, 0.52),
        ("@someone", 0.4, 0.6, 0.6, 0.62),
        ("tiny", 0.0, 0.1, 0.05, 0.12),
        ("low", 0.3, 0.9, 0.7, 0.93),
    ]
    assert [block[0] for block in title_blocks(lines)] == ["ham dono"]


def test_tracks_titles_and_ignores_flickers():
    first = ("hello there", 0.3, 0.5, 0.7, 0.53)
    second = ("goodbye", 0.4, 0.5, 0.6, 0.53)
    noise = ("xq", 0.4, 0.2, 0.6, 0.23)
    titles = track([[first], [first, noise], [first], [second], [second], [second]])
    assert [(t["text"], t["frames"]) for t in titles] == [
        ("hello there", [0, 1, 2]),
        ("goodbye", [3, 4, 5]),
    ]


def test_partial_duplicate_is_dropped():
    full = ("koi kissa hoga", 0.27, 0.5, 0.74, 0.53)
    cut_short = ("kissa hoga", 0.34, 0.5, 0.74, 0.53)
    titles = track([[full]] * 3 + [[cut_short]] * 3 + [[full]] * 3)
    assert [t["text"] for t in titles] == ["koi kissa hoga"]
