"""Tests for slot building and cut detection."""

import shutil
import subprocess

import pytest

from reel_analyzer.pipeline import build_slots, make_template


def test_tiny_slots_are_merged():
    slots = build_slots(5.0, [0.05, 2.0, 2.05, 4.95])
    assert [(s["start"], s["end"]) for s in slots] == [(0.0, 2.0), (2.0, 5.0)]


def test_weak_flickers_after_a_cut_are_ignored():
    cuts = [(2.0, 1.0), (2.1, 0.3), (2.2, 0.25), (2.5, 0.5)]
    assert len(build_slots(5.0, cuts)) == 3


def test_rapid_montage_keeps_every_strong_cut():
    cuts = [(t / 10, 0.6) for t in range(20, 40, 2)]
    assert len(build_slots(5.0, cuts)) == 11


def test_lone_short_section_is_a_transition():
    slots = build_slots(8.0, [(4.0, 1.0), (4.4, 1.0)])
    assert [s["type"] for s in slots] == ["media", "transition", "media"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_template_from_generated_video(tmp_path):
    video = tmp_path / "clip.mp4"
    inputs = []
    for color in ["black", "white", "black"]:
        inputs += ["-f", "lavfi", "-i", f"color={color}:size=180x320:duration=1:rate=30"]
    subprocess.run(
        ["ffmpeg", "-v", "error", *inputs, "-filter_complex", "concat=n=3", str(video)],
        check=True,
    )
    template = make_template(video, tmp_path / "out")
    assert [round(s["start"]) for s in template["slots"]] == [0, 1, 2]
    assert all((tmp_path / "out" / s["reference"]).is_file() for s in template["slots"])


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_audio_is_saved(tmp_path):
    video = tmp_path / "clip.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:size=180x320:duration=1",
         "-f", "lavfi", "-i", "sine=duration=1", str(video)],
        check=True,
    )
    assert make_template(video, tmp_path / "out")["audio"] == "audio.m4a"
    assert (tmp_path / "out" / "audio.m4a").is_file()


def test_steady_faint_changes_are_slots_but_lone_ones_are_not():
    beat = [(3.0 + 0.3 * i, 0.1) for i in range(6)]
    assert len(build_slots(8.0, beat)) == 7
    assert len(build_slots(8.0, [(2.0, 0.1), (5.0, 0.09)])) == 1


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_frame_after_the_picture_ends_uses_the_last_frame(tmp_path):
    video = tmp_path / "clip.mp4"  # one second of picture, two seconds of sound
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:size=180x320:duration=1",
         "-f", "lavfi", "-i", "sine=duration=2", str(video)],
        check=True,
    )
    from reel_analyzer.media import save_frame
    save_frame(video, 1.5, tmp_path / "late.jpg")
    assert (tmp_path / "late.jpg").is_file()


def test_two_photos_flipping_every_tenth_of_a_second_are_all_slots():
    cuts = [(round(0.1 * n, 3), 0.59) for n in range(1, 72)]
    slots = build_slots(7.2, cuts)
    assert len(slots) == 72
    assert all(s["type"] == "media" for s in slots)
