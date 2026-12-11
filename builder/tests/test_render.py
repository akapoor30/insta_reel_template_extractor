"""Tests for render.py."""

import json
import subprocess

import pytest
from PIL import Image

from reel_builder.render import BuildError, render


def template(tmp_path):
    spans = [(0, 1, "media"), (1, 1.4, "transition"), (1.4, 2.4, "media")]
    path = tmp_path / "template.json"
    slots = [{"start": s, "end": e, "type": t} for s, e, t in spans]
    path.write_text(json.dumps({"width": 180, "height": 320, "slots": slots}))
    return path


def test_renders_full_length_with_text(tmp_path):
    image = tmp_path / "a.png"
    Image.new("RGB", (400, 300), "red").save(image)
    output = tmp_path / "reel.mp4"
    render(template(tmp_path), [image, image], output, ["hello"])
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", output],
        capture_output=True, text=True, check=True,
    )
    assert float(probe.stdout) == pytest.approx(2.4, abs=0.1)


def test_wrong_number_of_files(tmp_path):
    with pytest.raises(BuildError, match="needs 2"):
        render(template(tmp_path), [], tmp_path / "reel.mp4")


def test_adds_audio_for_full_length(tmp_path):
    image = tmp_path / "a.png"
    Image.new("RGB", (180, 320), "red").save(image)
    song = tmp_path / "song.wav"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", str(song)], check=True
    )
    output = tmp_path / "reel.mp4"
    render(template(tmp_path), [image, image], output, audio=song)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=duration",
         "-of", "csv=p=0", output],
        capture_output=True, text=True, check=True,
    )
    assert float(probe.stdout) == pytest.approx(2.4, abs=0.1)


def test_keeps_original_title_only_when_asked(tmp_path):
    path = template(tmp_path)
    data = json.loads(path.read_text())
    data["titles"] = [{"id": 1, "image": "title_01.png", "start": 0, "end": 1}]
    path.write_text(json.dumps(data))
    Image.new("RGBA", (180, 320), "white").save(tmp_path / "title_01.png")
    image = tmp_path / "a.png"
    Image.new("RGB", (180, 320), "black").save(image)
    for keep, bright in [([], False), ([1], True)]:
        output, frame = tmp_path / f"{bright}.mp4", tmp_path / f"{bright}.png"
        render(path, [image, image], output, keep_titles=keep)
        subprocess.run(["ffmpeg", "-v", "error", "-i", output, "-frames:v", "1", frame], check=True)
        assert (Image.open(frame).convert("L").getpixel((90, 160)) > 200) is bright


def test_output_size_keeps_the_shape_with_even_numbers():
    from reel_builder.render import output_size
    assert output_size(720, 1280, 480) == (480, 854)
    assert output_size(720, 1280, 1080) == (1080, 1920)
    assert output_size(720, 1280, None) == (720, 1280)


def test_clip_edits_are_applied(tmp_path):
    import json
    import subprocess

    video = tmp_path / "clip.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:duration=3:rate=30", str(video)],
        check=True,
    )
    template = tmp_path / "template.json"
    template.write_text(json.dumps({
        "width": 180, "height": 320, "duration": 1,
        "slots": [{"id": 1, "start": 0, "end": 1, "type": "media"}],
    }))
    edit = {"rotate": 90, "flip": True, "zoom": 2, "panX": 0.5, "trimStart": 1, "trimEnd": 2.5, "speed": 2}
    out = tmp_path / "out.mp4"
    render(template, [video], out, edits=[edit])
    size = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert size == "180,320"


def test_transitions_and_motion_keep_the_reel_the_same_length(tmp_path):
    import json
    import subprocess

    from PIL import Image

    photos = []
    for number, colour in enumerate(["red", "green", "blue"]):
        photo = tmp_path / f"p{number}.png"
        Image.new("RGB", (300, 200), colour).save(photo)
        photos.append(photo)
    template = tmp_path / "template.json"
    template.write_text(json.dumps({
        "width": 180, "height": 320, "duration": 3,
        "slots": [{"id": n, "start": n - 1, "end": n, "type": "media"} for n in (1, 2, 3)],
    }))
    out = tmp_path / "out.mp4"
    render(
        template, photos, out,
        edits=[{"motion": "zoom-in"}, {"motion": "pan-left", "motionAmount": 0.4}, None],
        transitions=[None, {"type": "slideleft", "duration": 0.5}, {"type": "fade"}],
    )
    length = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True, check=True,
    ).stdout)
    assert abs(length - 3) < 0.1


def test_music_and_a_video_own_sound_are_mixed(tmp_path):
    import json
    import subprocess

    music = tmp_path / "music.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1", str(music)], check=True)
    clip = tmp_path / "clip.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=green:size=320x240:duration=1:rate=30",
         "-f", "lavfi", "-i", "sine=frequency=800:duration=1", "-shortest", str(clip)],
        check=True,
    )
    template = tmp_path / "template.json"
    template.write_text(json.dumps({
        "width": 180, "height": 320, "duration": 3,
        "slots": [{"id": 1, "start": 0, "end": 1, "type": "media"}, {"id": 2, "start": 1, "end": 3, "type": "media"}],
    }))
    from PIL import Image
    photo = tmp_path / "p.png"
    Image.new("RGB", (100, 100), "red").save(photo)
    out = tmp_path / "out.mp4"
    render(template, [photo, clip], out, edits=[None, {"volume": 1}],
           tracks=[{"kind": "music", "path": str(music), "loop": True, "volume": 0.5, "fadeOut": 0.5}])
    info = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True, check=True,
    ).stdout
    assert "audio" in info and "video" in info
    levels = subprocess.run(
        ["ffmpeg", "-i", str(out), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True
    ).stderr
    assert "mean_volume" in levels and "-91" not in levels  # there is real sound, not silence
