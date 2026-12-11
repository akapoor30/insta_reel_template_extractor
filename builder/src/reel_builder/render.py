"""Render a template and user media into an MP4."""

import json
import subprocess
import tempfile
from pathlib import Path

from reel_editor import (
    EditError,
    blend,
    clean_edit,
    clean_layer,
    clean_track,
    clean_transition,
    frame_filter,
    has_audio,
    layers_filter,
    mix_filter,
    prepare_audio,
    prepare_clip,
)

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_TYPES = {".mp4", ".mov", ".m4v", ".webm"}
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


def output_size(width: int, height: int, quality: int | None) -> tuple[int, int]:
    """Size with the short side set to `quality`, keeping the shape and even numbers."""
    if not quality:
        return width, height
    if quality < 100:
        raise BuildError("That resolution is too small.")
    short = min(width, height)
    return (round(width * quality / short / 2) * 2, round(height * quality / short / 2) * 2)


def render(
    template_file: Path,
    media: list[Path],
    output: Path,
    texts: list[str] = (),
    audio: Path | None = None,
    audio_start: float = 0.0,
    keep_titles: list[int] = (),
    quality: int | None = None,
    styles: list[dict] = (),
    edits: list[dict | None] = (),
    layers: list[list[dict]] = (),
    transitions: list[dict | None] = (),
    tracks: list[dict] = (),
) -> None:
    """Media and texts are matched, in order, to the template's media slots.

    `layers` holds a list of text, emoji and sticker layers per slot (see reel_editor.layers).
    `tracks` are extra sounds (music, voice-over, the reel's audio), each a dict with a `path`
    (see reel_editor.audio). A video's own sound is added when its edit has a `volume`.
    `transitions` holds, per slot, how it blends in from the one before (see reel_editor.transitions).
    `texts` and `styles` are a simpler way to add one title per slot. `quality` is the length
    of the video's short side in pixels (720 for 720p); by default the video keeps the template's size.
    """
    template = json.loads(template_file.read_text())
    width, height = output_size(template["width"], template["height"], quality)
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
    looks = iter(styles)
    stacks = iter(layers)
    blends = iter(transitions)
    changes = iter(edits)
    encode = ["-an", "-c:v", "libx264", "-pix_fmt", "yuv420p"]

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        parts = []
        written = 0
        before = None  # the part just made and its length in frames
        sounds = []  # video sounds to mix: (file, edit, slot start, slot length)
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
                try:
                    edit = clean_edit(next(changes, None))
                    original = next(files)
                    file = prepare_clip(original, edit, folder, number)
                except EditError as error:
                    raise BuildError(str(error)) from error
                if edit["volume"] and file.suffix.lower() in VIDEO_TYPES:
                    sounds.append((original, edit, slot["start"], frames / FPS))
                still = file.suffix.lower() in IMAGE_TYPES
                # Repeat an image or a short clip until the slot is full.
                source = ["-loop", "1"] if still else ["-stream_loop", "-1"]
                source += ["-i", str(file)]
                chain = f"[0:v]{frame_filter(edit, width, height, frames, FPS)},setsar=1,fps={FPS}"
                text = next(captions, "")
                look = next(looks, None)
                try:
                    stack = [clean_layer(layer, layer.get("path")) for layer in next(stacks, None) or []]
                    if text:
                        stack.insert(0, clean_layer({**(look or {}), "text": text}))
                    if stack:
                        extra, more = layers_filter(stack, folder, number, width, height)
                        source += extra
                        chain += "[base];" + more
                except EditError as error:
                    raise BuildError(str(error)) from error
                try:
                    fade = clean_transition(next(blends, None))
                except EditError as error:
                    raise BuildError(str(error)) from error
                if fade and before:
                    raw = folder / f"raw_{number:03}.mp4"
                    _ffmpeg(*source, "-filter_complex", chain, "-frames:v", str(frames), *encode, str(raw))
                    blend(before[0], before[1], raw, frames, fade, FPS, part)
                else:
                    _ffmpeg(*source, "-filter_complex", chain, *end)
            before = (part, frames)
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
                chain.append(f"[{number}:v]scale={width}:{height}[t{number}]")
                chain.append(f"[{last}][t{number}]overlay=enable='{when}'[v{number}]")
                last = f"v{number}"
            _ffmpeg(*joined, *inputs, "-filter_complex", ";".join(chain),
                    "-map", f"[{last}]", *encode, str(titled))
            joined = ["-i", str(titled)]
        length = written / FPS
        try:
            mix = [clean_track({**t, "kind": t.get("kind", "music")}, t.get("path")) for t in tracks]
            if audio:
                mix.insert(0, clean_track({"kind": "reel", "offset": audio_start}, audio))
            prepared = []
            for number, track in enumerate(mix):
                room = length - track["start"]
                if room <= 0.05:
                    continue
                wav, seconds = prepare_audio(
                    Path(track["path"]), folder, f"track_{number}", offset=track["offset"],
                    loop=track["loop"], room=room,
                )
                prepared.append(({**track, "path": str(wav)}, seconds))
            for number, (file, edit, start, seconds) in enumerate(sounds):
                if not has_audio(file):
                    continue
                span = None if edit["trimEnd"] is None else edit["trimEnd"] - edit["trimStart"]
                wav, played = prepare_audio(
                    file, folder, f"clip_{number}", offset=edit["trimStart"], length=span,
                    speed=edit["speed"], loop=True, room=seconds,
                )
                track = clean_track({"kind": "clip", "start": start, "volume": edit["volume"]}, wav)
                prepared.append((track, played))
        except EditError as error:
            raise BuildError(str(error)) from error
        if not prepared:
            _ffmpeg(*joined, "-c", "copy", str(output))
            return
        inputs = [item for track, _ in prepared for item in ("-i", track["path"])]
        _ffmpeg(
            *joined, *inputs, "-filter_complex", mix_filter(prepared, length),
            "-map", "0:v:0", "-map", "[mix]", "-c:v", "copy", "-c:a", "aac", "-t", str(length), str(output),
        )
