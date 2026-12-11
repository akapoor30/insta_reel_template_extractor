"""Find cuts and extract frames from a video."""

import json
import re
import subprocess
from pathlib import Path

from .exceptions import MediaError


def _run(*command: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(command, capture_output=True, text=True, check=True)
    except FileNotFoundError as error:
        raise MediaError("ffmpeg is not installed.") from error
    except subprocess.CalledProcessError as error:
        raise MediaError(error.stderr.strip()[-500:]) from error


def probe(video: Path) -> tuple[float, int, int]:
    """Return duration in seconds, width and height."""
    out = _run(
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration", "-of", "json", str(video),
    ).stdout
    data = json.loads(out)
    if not data.get("streams"):
        raise MediaError("The file has no video.")
    stream = data["streams"][0]
    return float(data["format"]["duration"]), stream["width"], stream["height"]


def find_cuts(video: Path, threshold: float = 0.04) -> list[tuple[float, float]]:
    """(time, strength) of every noticeable change. Weak ones need filtering by the caller."""
    log = _run(
        "ffmpeg", "-hide_banner", "-i", str(video), "-an",
        "-vf", f"select='gt(scene,{threshold})',metadata=print", "-f", "null", "-",
    ).stderr
    pairs = re.findall(r"pts_time:([\d.]+)[^\n]*\n[^\n]*lavfi\.scene_score=([\d.]+)", log)
    return [(float(time), float(score)) for time, score in pairs]


def save_frame(video: Path, time: float, target: Path) -> None:
    """Save the frame at `time`. If the picture ends sooner (sound can outlast it), step back until one exists."""
    for back in (0, 0.1, 0.25, 0.5, 1, 2, 4, 8, time):
        seek = max(time - back, 0)
        _run(
            "ffmpeg", "-v", "error", "-y", "-ss", f"{seek:.3f}", "-i", str(video),
            "-frames:v", "1", "-pix_fmt", "yuvj420p", str(target),
        )
        if target.is_file():
            return
    raise MediaError(f"No frame at {time:.2f}s.")


def extract_audio(video: Path, target: Path) -> bool:
    """Save the video's sound as AAC. Returns False if it has none."""
    streams = _run(
        "ffprobe", "-v", "error", "-select_streams", "a",
        "-show_entries", "stream=index", "-of", "csv=p=0", str(video),
    ).stdout
    if not streams.strip():
        return False
    _run("ffmpeg", "-v", "error", "-y", "-i", str(video), "-vn", "-c:a", "aac", str(target))
    return True
