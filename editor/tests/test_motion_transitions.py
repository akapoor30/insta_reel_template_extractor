import subprocess

import pytest

from reel_editor import (
    TRANSITIONS,
    EditError,
    blend,
    clean_edit,
    clean_transition,
    frame_filter,
    motion_filters,
)


def _video(path, colour, frames=30):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={colour}:size=180x320:rate=30",
         "-frames:v", str(frames), "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )


def _count(path):
    return int(subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries",
         "stream=nb_read_frames", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip())


def _pixel(path, at):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"select='eq(n,{at})',crop=4:4:90:160,scale=1:1",
         "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True,
    ).stdout
    return tuple(raw[:3])


@pytest.mark.parametrize("motion", ["zoom-in", "zoom-out", "pan-left", "pan-right", "pan-up", "pan-down"])
def test_motion_keeps_size_and_length(tmp_path, motion):
    picture = tmp_path / "p.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=400x300", "-frames:v", "1",
                    str(picture)], check=True)
    out = tmp_path / "o.mp4"
    chain = frame_filter(clean_edit({"motion": motion, "motionAmount": 0.5}), 180, 320, 24, 30)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", str(picture), "-vf", chain,
                    "-frames:v", "24", "-pix_fmt", "yuv420p", str(out)], check=True)
    assert _count(out) == 24


def test_no_motion_adds_nothing():
    assert motion_filters(clean_edit(None), 180, 320, 30, 30) == []
    assert motion_filters(clean_edit({"motion": "zoom-in"}), 180, 320, 1, 30) == []
    for bad in ({"motion": "spin"}, {"motionAmount": 3}):
        with pytest.raises(EditError):
            clean_edit(bad)


def test_transitions_are_checked():
    assert clean_transition(None) is None
    assert clean_transition({"type": "none"}) is None
    assert clean_transition({"type": "fade"}) == {"type": "fade", "duration": 0.4}
    for bad in ({"type": "spin"}, {"type": "fade", "duration": 5}, {"type": "fade", "duration": "x"}):
        with pytest.raises(EditError):
            clean_transition(bad)


@pytest.mark.parametrize("kind", [k for k in TRANSITIONS if k != "none"])
def test_every_transition_renders_and_keeps_the_length(tmp_path, kind):
    first, second, out = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "o.mp4"
    _video(first, "red", 30)
    _video(second, "blue", 30)
    blend(first, 30, second, 30, {"type": kind, "duration": 0.5}, 30, out)
    assert _count(out) == 30


def test_fade_goes_from_the_old_picture_to_the_new_one(tmp_path):
    first, second, out = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "o.mp4"
    _video(first, "red", 30)
    _video(second, "blue", 30)
    blend(first, 30, second, 30, {"type": "fade", "duration": 0.5}, 30, out)
    start, end = _pixel(out, 0), _pixel(out, 29)
    assert start[0] > 200 > start[2]  # starts red
    assert end[2] > 200 > end[0]  # ends blue


def test_a_tiny_blend_is_just_a_cut(tmp_path):
    first, second, out = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "o.mp4"
    _video(first, "red", 30)
    _video(second, "blue", 2)
    blend(first, 30, second, 2, {"type": "fade", "duration": 0.5}, 30, out)
    assert _count(out) == 2
