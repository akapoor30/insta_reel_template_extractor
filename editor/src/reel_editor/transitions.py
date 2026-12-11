"""Blends between one slot and the next."""

from pathlib import Path

from .clip import EditError, _ffmpeg

# id -> (label, ffmpeg xfade name)
TRANSITIONS: dict[str, tuple[str, str]] = {
    "none": ("Cut", ""),
    "fade": ("Fade", "fade"),
    "dissolve": ("Dissolve", "dissolve"),
    "fadeblack": ("Dip to black", "fadeblack"),
    "fadewhite": ("Dip to white", "fadewhite"),
    "slideleft": ("Slide left", "slideleft"),
    "slideright": ("Slide right", "slideright"),
    "slideup": ("Slide up", "slideup"),
    "slidedown": ("Slide down", "slidedown"),
    "wipeleft": ("Wipe left", "wipeleft"),
    "wiperight": ("Wipe right", "wiperight"),
    "circleopen": ("Circle open", "circleopen"),
    "circleclose": ("Circle close", "circleclose"),
    "zoomin": ("Zoom in", "zoomin"),
    "pixelize": ("Pixelate", "pixelize"),
    "radial": ("Radial wipe", "radial"),
    "squeezeh": ("Squeeze", "squeezeh"),
    "hlslice": ("Slices", "hlslice"),
}
DEFAULT_SECONDS = 0.4


def clean_transition(transition: dict | None) -> dict | None:
    """Check a transition into a slot. A cut (or nothing) comes back as None."""
    if not transition or transition.get("type", "none") == "none":
        return None
    kind = transition["type"]
    if kind not in TRANSITIONS:
        raise EditError("Unknown transition.")
    try:
        seconds = float(transition.get("duration", DEFAULT_SECONDS))
    except (TypeError, ValueError) as error:
        raise EditError("A transition length is not a number.") from error
    if not 0.1 <= seconds <= 2:
        raise EditError("A transition lasts between 0.1 and 2 seconds.")
    return {"type": kind, "duration": seconds}


def blend(previous: Path, previous_frames: int, incoming: Path, frames: int, transition: dict,
          fps: int, target: Path) -> None:
    """Replace the start of `incoming` with a blend from the end of `previous`.

    The slot keeps its length, so the rest of the reel stays in time with the audio.
    The blend never runs longer than most of either slot.
    """
    seconds = min(transition["duration"], 0.8 * previous_frames / fps, 0.8 * frames / fps)
    if seconds < 2 / fps:  # too short to see; leave it as a cut
        incoming.replace(target)
        return
    start = max(0.0, previous_frames / fps - seconds)
    _ffmpeg(
        "-ss", f"{start:.4f}", "-t", f"{seconds:.4f}", "-i", str(previous), "-i", str(incoming),
        "-filter_complex",
        f"[0:v][1:v]xfade=transition={TRANSITIONS[transition['type']][1]}:duration={seconds:.4f}:offset=0",
        "-frames:v", str(frames), "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(target),
    )
