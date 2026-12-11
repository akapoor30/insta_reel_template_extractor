"""Edits to one photo or video: frame, rotate, flip, trim and speed."""

import math
import subprocess
from pathlib import Path

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}


class EditError(Exception):
    """An edit is invalid or could not be applied."""


def _ffmpeg(*args: str) -> None:
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args], capture_output=True, text=True, check=True)
    except FileNotFoundError as error:
        raise EditError("ffmpeg is not installed.") from error
    except subprocess.CalledProcessError as error:
        raise EditError(error.stderr.strip()[-500:]) from error


DEFAULT_EDIT = {
    "rotate": 0, "flip": False, "zoom": 1.0, "panX": 0.0, "panY": 0.0,
    "trimStart": 0.0, "trimEnd": None, "speed": 1.0,
    # Look. Brightness is added to each colour (0 to 1 scale); the others are multipliers.
    "brightness": 0.0, "contrast": 1.0, "saturation": 1.0, "warmth": 0.0,
    "blur": 0.0, "sharpen": 0.0, "vignette": 0.0,
    # Motion over the slot: a slow zoom or pan. Strength is how far it goes (0.2 = 20% closer).
    "motion": "none", "motionAmount": 0.2,
    # A video's own sound, as a share of full volume. 0 keeps it silent.
    "volume": 0.0,
}

MOTIONS = ("none", "zoom-in", "zoom-out", "pan-left", "pan-right", "pan-up", "pan-down")

# name -> (lowest, highest) allowed value
LOOK_RANGES = {
    "brightness": (-0.5, 0.5), "contrast": (0.5, 2.0), "saturation": (0.0, 3.0), "warmth": (-1.0, 1.0),
    "blur": (0.0, 1.0), "sharpen": (0.0, 2.0), "vignette": (0.0, 1.0),
}


def clean_edit(edit: dict | None) -> dict:
    """Check a clip's edits and fill in the defaults."""
    edit = {**DEFAULT_EDIT, **(edit or {})}
    try:
        out = {
            "rotate": int(edit["rotate"]) % 360,
            "flip": bool(edit["flip"]),
            "zoom": float(edit["zoom"]),
            "panX": float(edit["panX"]),
            "panY": float(edit["panY"]),
            "trimStart": float(edit["trimStart"]),
            "trimEnd": None if edit["trimEnd"] is None else float(edit["trimEnd"]),
            "speed": float(edit["speed"]),
        }
        out.update({name: float(edit[name]) for name in LOOK_RANGES})
    except (TypeError, ValueError) as error:
        raise EditError("An edit has a value that is not a number.") from error
    try:
        out["volume"] = float(edit["volume"])
    except (TypeError, ValueError) as error:
        raise EditError("Volume is not a number.") from error
    if not 0 <= out["volume"] <= 2:
        raise EditError("Volume is between 0 and 200%.")
    if edit["motion"] not in MOTIONS:
        raise EditError("Unknown motion.")
    out["motion"] = edit["motion"]
    try:
        out["motionAmount"] = float(edit["motionAmount"])
    except (TypeError, ValueError) as error:
        raise EditError("Motion strength is not a number.") from error
    if not 0.05 <= out["motionAmount"] <= 1:
        raise EditError("Motion strength is between 0.05 and 1.")
    for name, (low, high) in LOOK_RANGES.items():
        if not low <= out[name] <= high:
            raise EditError(f"{name.capitalize()} is between {low} and {high}.")
    if out["rotate"] not in (0, 90, 180, 270):
        raise EditError("Rotate in steps of 90 degrees.")
    if not 1 <= out["zoom"] <= 5:
        raise EditError("Zoom is between 1x and 5x.")
    if not (-1 <= out["panX"] <= 1 and -1 <= out["panY"] <= 1):
        raise EditError("Position is out of range.")
    if not 0.25 <= out["speed"] <= 4:
        raise EditError("Speed is between 0.25x and 4x.")
    if out["trimStart"] < 0 or (out["trimEnd"] is not None and out["trimEnd"] <= out["trimStart"]):
        raise EditError("The trim end must come after its start.")
    return out


def colour_matrix(saturation: float, warmth: float) -> list[float]:
    """Row-major 3x3 mix of red, green and blue. The preview uses the same numbers."""
    s = saturation
    rows = [
        [0.213 + 0.787 * s, 0.715 - 0.715 * s, 0.072 - 0.072 * s],
        [0.213 - 0.213 * s, 0.715 + 0.285 * s, 0.072 - 0.072 * s],
        [0.213 - 0.213 * s, 0.715 - 0.715 * s, 0.072 + 0.928 * s],
    ]
    scale = [1 + 0.2 * warmth, 1, 1 - 0.2 * warmth]  # warm: more red, less blue
    return [round(value * scale[r], 5) for r, row in enumerate(rows) for value in row]


def look_filters(edit: dict, width: int) -> list[str]:
    """Colour, blur, sharpen and vignette, in the order the preview draws them."""
    steps = []
    if edit["brightness"] or edit["contrast"] != 1:
        curve = f"'clip((val/maxval-0.5)*{edit['contrast']}+0.5+{edit['brightness']},0,1)*maxval'"
        steps.append(f"lutrgb=r={curve}:g={curve}:b={curve}")
    if edit["saturation"] != 1 or edit["warmth"]:
        names = ["rr", "rg", "rb", "gr", "gg", "gb", "br", "bg", "bb"]
        values = colour_matrix(edit["saturation"], edit["warmth"])
        steps.append("colorchannelmixer=" + ":".join(f"{n}={v}" for n, v in zip(names, values, strict=True)))
    if edit["sharpen"]:
        steps.append(f"unsharp=3:3:{edit['sharpen']}:3:3:0")
    if edit["blur"]:
        steps.append(f"gblur=sigma={edit['blur'] * 0.02 * width:.2f}")
    if edit["vignette"]:
        steps.append(f"vignette=angle={math.pi / 2 * (1 - 0.75 * edit['vignette']):.4f}")
    return steps


def motion_filters(edit: dict, width: int, height: int, frames: int, fps: int) -> list[str]:
    """A slow zoom or pan across `frames` frames. The preview (web/edit.js) follows the same path."""
    kind, amount = edit["motion"], edit["motionAmount"]
    if kind == "none" or frames < 2:
        return []
    progress = f"min(1,on/{frames - 1})"
    zoom = {
        "zoom-in": f"1+{amount}*{progress}",
        "zoom-out": f"1+{amount}*(1-{progress})",
    }.get(kind, f"1+{amount}")
    along = {"pan-left": f"(1-{progress})", "pan-right": progress}.get(kind, "0.5")
    down = {"pan-up": f"(1-{progress})", "pan-down": progress}.get(kind, "0.5")
    return [
        f"fps={fps}", "scale=iw*2:ih*2:flags=bicubic",  # extra pixels keep the movement smooth
        f"zoompan=z='{zoom}':x='(iw-iw/zoom)*{along}':y='(ih-ih/zoom)*{down}':d=1:s={width}x{height}:fps={fps}",
    ]


def frame_filter(edit: dict, width: int, height: int, frames: int = 0, fps: int = 30) -> str:
    """Flip, rotate, zoom and reposition, fill the frame, add motion, then apply the look."""
    steps = []
    if edit["flip"]:
        steps.append("hflip")
    steps += {0: [], 90: ["transpose=1"], 180: ["hflip", "vflip"], 270: ["transpose=2"]}[edit["rotate"]]
    zoom_w, zoom_h = math.ceil(width * edit["zoom"]), math.ceil(height * edit["zoom"])
    steps.append(f"scale={zoom_w}:{zoom_h}:force_original_aspect_ratio=increase")
    steps.append(
        f"crop={width}:{height}:(iw-{width})/2*(1+{edit['panX']}):(ih-{height})/2*(1+{edit['panY']})"
    )
    steps += motion_filters(edit, width, height, frames, fps)
    return ",".join(steps + look_filters(edit, width))


def prepare_clip(file: Path, edit: dict, folder: Path, number: int) -> Path:
    """Cut a video to its trim and change its speed. Photos and untouched clips pass through."""
    if file.suffix.lower() in IMAGE_TYPES or (
        edit["trimStart"] == 0 and edit["trimEnd"] is None and edit["speed"] == 1
    ):
        return file
    target = folder / f"clip_{number:03}.mp4"
    cut = ["-ss", str(edit["trimStart"])]
    if edit["trimEnd"] is not None:
        cut += ["-t", str(edit["trimEnd"] - edit["trimStart"])]
    _ffmpeg(
        *cut, "-i", str(file), "-an", "-vf", f"setpts=PTS/{edit['speed']}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(target),
    )
    return target
