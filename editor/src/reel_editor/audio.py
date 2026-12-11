"""Sound for a reel: music, voice-over, a video's own sound and the original reel's audio.

Every sound is first cut to a plain WAV (`prepare_audio`), then all of them are mixed in one
ffmpeg step (`mix_filter`), so the maths for volume, fades and timing is in one place.
"""

import json
import subprocess
from pathlib import Path

from .clip import EditError, _ffmpeg

KINDS = ("music", "voice", "reel", "clip")
DEFAULT_TRACK = {"kind": "music", "start": 0.0, "offset": 0.0, "volume": 1.0, "fadeIn": 0.0, "fadeOut": 0.0, "loop": False}
FINAL_FADE = 0.5  # the whole reel ends with a short fade, so it never stops with a click


def clean_track(track: dict, path: Path | None) -> dict:
    """Check one sound and fill in the defaults. `path` is where its file is."""
    if not isinstance(track, dict):
        raise EditError("A sound is malformed.")
    track = {**DEFAULT_TRACK, **track}
    if track["kind"] not in KINDS:
        raise EditError("Unknown kind of sound.")
    try:
        out = {name: float(track[name]) for name in ("start", "offset", "volume", "fadeIn", "fadeOut")}
    except (TypeError, ValueError) as error:
        raise EditError("A sound has a value that is not a number.") from error
    if not 0 <= out["start"] <= 600 or not 0 <= out["offset"] <= 36000:
        raise EditError("A sound starts at a time that is out of range.")
    if not 0 <= out["volume"] <= 2:
        raise EditError("Volume is between 0 and 200%.")
    if not (0 <= out["fadeIn"] <= 10 and 0 <= out["fadeOut"] <= 10):
        raise EditError("Fades are up to 10 seconds.")
    out.update(kind=track["kind"], loop=bool(track["loop"]))
    if path is None or not Path(path).is_file():
        raise EditError("A sound is missing its file.")
    out["path"] = str(path)
    return out


def has_audio(file: Path) -> bool:
    """Whether a media file has a sound stream."""
    found = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
         str(file)], capture_output=True, text=True, check=False,
    )
    return bool(found.stdout.strip())


def duration(file: Path) -> float:
    found = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(file)],
        capture_output=True, text=True, check=False,
    )
    try:
        return float(json.loads(found.stdout)["format"]["duration"])
    except (ValueError, KeyError):
        raise EditError("A sound file could not be read.") from None


def _tempo(speed: float) -> str:
    """atempo only takes 0.5 to 2 at a time, so a bigger change is done in two steps."""
    steps = []
    while speed > 2:
        steps.append(2.0)
        speed /= 2
    while speed < 0.5:
        steps.append(0.5)
        speed /= 0.5
    steps.append(speed)
    return ",".join(f"atempo={step:.4f}" for step in steps)


def prepare_audio(
    source: Path, folder: Path, name: str, *, offset: float = 0.0, length: float | None = None,
    speed: float = 1.0, loop: bool = False, room: float,
) -> tuple[Path, float]:
    """Cut a sound to WAV: start at `offset`, optionally play only `length` seconds of it at `speed`.

    If `loop` it repeats to fill `room` seconds; otherwise it is cut to `room` at most.
    Returns the WAV and how long it is.
    """
    cut = folder / f"{name}_cut.wav"
    window = ["-t", str(length)] if length else []
    tempo = ["-af", _tempo(speed)] if speed != 1 else []
    _ffmpeg("-ss", str(offset), *window, "-i", str(source), "-vn", *tempo, "-ar", "44100", "-ac", "2", str(cut))
    if not cut.is_file() or duration(cut) <= 0:
        raise EditError("That sound has nothing to play from the chosen start.")
    target = folder / f"{name}.wav"
    repeat = ["-stream_loop", "-1"] if loop else []
    _ffmpeg(*repeat, "-i", str(cut), "-t", f"{room:.4f}", str(target))
    return target, min(duration(target), room)


def mix_filter(prepared: list[tuple[dict, float]], total: float) -> str:
    """The filter that mixes sounds into `[mix]`. Inputs 1.. are the prepared WAVs, in order.

    `prepared` holds each track and the length of its WAV; `total` is the reel's length.
    """
    parts, labels = [], []
    for index, (track, length) in enumerate(prepared, start=1):
        steps = [f"volume={track['volume']:.3f}"]
        if track["fadeIn"]:
            steps.append(f"afade=t=in:st=0:d={min(track['fadeIn'], length):.3f}")
        if track["fadeOut"]:
            fade = min(track["fadeOut"], length)
            steps.append(f"afade=t=out:st={max(0.0, length - fade):.3f}:d={fade:.3f}")
        steps.append(f"adelay={round(track['start'] * 1000)}:all=1")
        parts.append(f"[{index}:a]{','.join(steps)}[a{index}]")
        labels.append(f"[a{index}]")
    fade_at = max(0.0, total - FINAL_FADE)
    parts.append(
        f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0,apad,"
        f"atrim=duration={total:.4f},afade=t=out:st={fade_at:.4f}:d={FINAL_FADE},alimiter=limit=0.95[mix]"
    )
    return ";".join(parts)
