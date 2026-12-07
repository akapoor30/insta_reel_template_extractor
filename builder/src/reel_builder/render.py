"""Render a template and user media into an MP4."""

import json
import subprocess
import tempfile
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
FPS = 30


class BuildError(Exception):
    """The reel could not be built."""


def _ffmpeg(*args: str) -> None:
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", *args], capture_output=True, text=True, check=True
        )
    except FileNotFoundError as error:
        raise BuildError("ffmpeg is not installed.") from error
    except subprocess.CalledProcessError as error:
        raise BuildError(error.stderr.strip()[-500:]) from error


def _text_layer(text: str, width: int, height: int, target: Path) -> None:
    """White outlined text near the top, on a transparent picture."""
    layer = Image.new("RGBA", (width, height))
    size = width // 18
    ImageDraw.Draw(layer).multiline_text(
        (width / 2, height * 0.12),
        textwrap.fill(text, 30),
        font=ImageFont.load_default(size),
        fill="white",
        stroke_width=max(1, size // 12),
        stroke_fill="black",
        anchor="ma",
        align="center",
    )
    layer.save(target)


def render(
    template_file: Path,
    media: list[Path],
    output: Path,
    texts: list[str] = (),
    audio: Path | None = None,
    audio_start: float = 0.0,
    keep_titles: list[int] = (),
) -> None:
    """Media and texts are matched, in order, to the template's media slots."""
    template = json.loads(template_file.read_text())
    width, height = template["width"], template["height"]
    needed = sum(slot["type"] == "media" for slot in template["slots"])
    if len(media) != needed:
        raise BuildError(f"This template needs {needed} files, got {len(media)}.")
    if len(texts) > needed:
        raise BuildError(f"This template takes at most {needed} texts.")
    for file in [*media, *([audio] if audio else [])]:
        if not file.is_file():
            raise BuildError(f"File not found: {file}")

    originals = [t for t in template.get("titles", []) if t["id"] in keep_titles]
    for title in originals:
        if not (template_file.parent / title["image"]).is_file():
            raise BuildError("A title picture is missing. Make the template again.")
    files = iter(media)
    captions = iter(texts)
    fill = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    encode = ["-an", "-c:v", "libx264", "-pix_fmt", "yuv420p"]

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        parts = []
        written = 0
        for number, slot in enumerate(template["slots"]):
            # Count frames from the start so rounding does not add up.
            frames = round(slot["end"] * FPS) - written
            written += frames
            part = folder / f"part_{number:03}.mp4"
            end = ["-frames:v", str(frames), *encode, str(part)]
            if slot["type"] == "transition":
                white = f"color=white:size={width}x{height}:rate={FPS}"
                _ffmpeg("-f", "lavfi", "-i", white, *end)
            else:
                file = next(files)
                still = file.suffix.lower() in IMAGE_TYPES
                # Repeat an image or a short clip until the slot is full.
                source = ["-loop", "1"] if still else ["-stream_loop", "-1"]
                source += ["-i", str(file)]
                chain = f"[0:v]{fill},setsar=1,fps={FPS}"
                text = next(captions, "")
                if text:
                    overlay = folder / f"text_{number:03}.png"
                    _text_layer(text, width, height, overlay)
                    source += ["-i", str(overlay)]
                    chain += "[base];[base][1:v]overlay"
                _ffmpeg(*source, "-filter_complex", chain, *end)
            parts.append(part)
        listing = folder / "parts.txt"
        listing.write_text("".join(f"file '{part.name}'\n" for part in parts))
        output.parent.mkdir(parents=True, exist_ok=True)
        joined = ["-f", "concat", "-i", str(listing)]
        if originals:
            titled = folder / "titled.mp4"
            inputs, chain, last = [], [], "0:v"
            for number, title in enumerate(originals, start=1):
                inputs += ["-i", str(template_file.parent / title["image"])]
                when = f"between(t,{title['start']},{title['end'] - 0.001})"
                chain.append(f"[{last}][{number}:v]overlay=enable='{when}'[v{number}]")
                last = f"v{number}"
            _ffmpeg(*joined, *inputs, "-filter_complex", ";".join(chain),
                    "-map", f"[{last}]", *encode, str(titled))
            joined = ["-i", str(titled)]
        if not audio:
            _ffmpeg(*joined, "-c", "copy", str(output))
            return
        length = written / FPS
        # Pad short audio with silence, cut long audio, and fade out at the end.
        sound = f"apad,atrim=duration={length},afade=t=out:st={max(0, length - 0.5)}:d=0.5"
        _ffmpeg(
            *joined, "-ss", str(audio_start), "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0", "-af", sound,
            "-c:v", "copy", "-c:a", "aac", "-t", str(length), str(output),
        )
