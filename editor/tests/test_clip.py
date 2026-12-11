import subprocess

import pytest

from reel_editor import EditError, clean_edit, frame_filter, prepare_clip


def _clip(path, seconds=3):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
         f"testsrc=size=320x240:duration={seconds}:rate=30", str(path)],
        check=True,
    )


def _size(path):
    return subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=width,height,duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


def test_defaults_are_filled_in():
    assert clean_edit(None)["zoom"] == 1.0
    assert clean_edit({"rotate": 450})["rotate"] == 90


@pytest.mark.parametrize(
    "bad",
    [{"zoom": 9}, {"rotate": 45}, {"speed": 10}, {"panX": 2}, {"trimStart": 2, "trimEnd": 1}, {"zoom": "x"}],
)
def test_bad_edits_are_refused(bad):
    with pytest.raises(EditError):
        clean_edit(bad)


def test_frame_fills_the_requested_size(tmp_path):
    video = tmp_path / "clip.mp4"
    _clip(video)
    out = tmp_path / "out.mp4"
    chain = frame_filter(clean_edit({"rotate": 90, "flip": True, "zoom": 2, "panX": 0.5}), 180, 320)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", chain, "-frames:v", "5", str(out)], check=True)
    assert _size(out).startswith("180,320")


def test_trim_and_speed_shorten_a_clip(tmp_path):
    video = tmp_path / "clip.mp4"
    _clip(video)
    cut = prepare_clip(video, clean_edit({"trimStart": 1, "trimEnd": 2, "speed": 2}), tmp_path, 1)
    assert cut != video
    assert 0.4 < float(_size(cut).split(",")[-1]) < 0.7  # one second at double speed


def test_untouched_clips_and_photos_pass_through(tmp_path):
    video = tmp_path / "clip.mp4"
    photo = tmp_path / "pic.jpg"
    assert prepare_clip(video, clean_edit(None), tmp_path, 1) == video
    assert prepare_clip(photo, clean_edit({"speed": 2}), tmp_path, 2) == photo


def test_look_is_applied_and_checked(tmp_path):
    video = tmp_path / "clip.mp4"
    _clip(video)
    look = {
        "brightness": 0.1, "contrast": 1.3, "saturation": 1.5, "warmth": 0.4,
        "blur": 0.3, "sharpen": 1, "vignette": 0.6,
    }
    chain = frame_filter(clean_edit(look), 180, 320)
    for name in ("lutrgb", "colorchannelmixer", "unsharp", "gblur", "vignette"):
        assert name in chain
    out = tmp_path / "out.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", chain, "-frames:v", "5", str(out)], check=True)
    assert _size(out).startswith("180,320")
    assert "lutrgb" not in frame_filter(clean_edit(None), 180, 320)
    with pytest.raises(EditError):
        clean_edit({"contrast": 5})


def test_colour_matrix_keeps_grey_when_only_warmed():
    from reel_editor import colour_matrix
    assert colour_matrix(1, 0) == [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
    grey = colour_matrix(0, 0)  # no colour: every row is the same brightness mix
    assert grey[0:3] == grey[3:6] == grey[6:9]
