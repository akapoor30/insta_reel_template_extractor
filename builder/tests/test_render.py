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
