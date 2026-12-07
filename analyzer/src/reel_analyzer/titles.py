"""Find titles written on the video and lift them out as transparent pictures.

Uses the text recognition built into macOS. Only light-coloured lettering is
kept; coloured text and emoji are not captured. Text that stays put for under a
second, or sits in the bottom strip, is ignored.
"""

import subprocess
import sys
import tempfile
from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

FPS = 5


def _read_lines(frame: Path) -> list[tuple]:
    """Return (text, left, top, right, bottom) per line, as fractions of the frame."""
    import Vision
    from Foundation import NSURL

    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    url = NSURL.fileURLWithPath_(str(frame))
    handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
    handler.performRequests_error_([request], None)
    lines = []
    for result in request.results() or []:
        box = result.boundingBox()
        left, top = box.origin.x, 1 - box.origin.y - box.size.height
        text = str(result.topCandidates_(1)[0].string())
        lines.append((text, left, top, left + box.size.width, top + box.size.height))
    return lines


def title_blocks(lines: list[tuple]) -> list[tuple]:
    """Drop watermarks and tiny text, and join lines stacked together."""
    blocks = []
    for text, left, top, right, bottom in sorted(lines, key=lambda line: line[2]):
        if top > 0.85 or "@" in text:
            continue
        if blocks and top - blocks[-1][4] < 0.035:
            old = blocks.pop()
            text = f"{old[0]} {text}"
            left, top = min(left, old[1]), old[2]
            right, bottom = max(right, old[3]), max(bottom, old[4])
        blocks.append((text, left, top, right, bottom))
    # Small marks and single letters are rarely titles.
    return [block for block in blocks if block[3] - block[1] >= 0.12]


def track(frames: list[list[tuple]]) -> list[dict]:
    """Group the same title across frames. Needs at least three sightings."""
    found = []
    for index, blocks in enumerate(frames):
        for text, *box in blocks:
            for title in reversed(found):
                if (
                    index - title["frames"][-1] <= 2 * FPS
                    and abs(box[1] - title["box"][1]) < 0.04
                    and abs(box[0] - title["box"][0]) < 0.06
                    and SequenceMatcher(None, text.lower(), title["text"].lower()).ratio() > 0.5
                ):
                    title["frames"].append(index)
                    title["texts"].append(text)
                    old = title["box"]
                    title["box"] = [min(old[0], box[0]), min(old[1], box[1]),
                                    max(old[2], box[2]), max(old[3], box[3])]
                    break
            else:
                found.append({"text": text, "texts": [text], "box": box, "frames": [index]})
    kept = [title for title in found if len(title["frames"]) >= 3]
    kept = [title for title in kept if not any(_inside(title, other) for other in kept)]
    for title in kept:
        title["text"] = max(title["texts"], key=title["texts"].count)
    return kept


def _inside(title: dict, other: dict) -> bool:
    """True if title is a partial duplicate of the longer-lasting other."""
    if other is title or len(other["frames"]) < len(title["frames"]):
        return False
    if len(other["frames"]) == len(title["frames"]) and id(other) > id(title):
        return False
    a, b = title["box"], other["box"]
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    area = (a[2] - a[0]) * (a[3] - a[1])
    return area > 0 and overlap / area > 0.5 and title["frames"][0] >= other["frames"][0] - 2 \
        and title["frames"][-1] <= other["frames"][-1] + 2


def lift(frames: list[Path], box: list[float]) -> Image.Image:
    """Cut the lettering out: it stays light while the picture behind it changes."""
    steady = None
    for frame in frames:
        with Image.open(frame) as image:
            red, green, blue = image.convert("RGB").split()
        darkest = ImageChops.darker(ImageChops.darker(red, green), blue)
        steady = darkest if steady is None else ImageChops.darker(steady, darkest)
    width, height = steady.size
    pad_x, pad_y = round(width * 0.03), round(height * 0.012)
    area = (
        max(0, round(box[0] * width) - pad_x), max(0, round(box[1] * height) - pad_y),
        min(width, round(box[2] * width) + pad_x), min(height, round(box[3] * height) + pad_y),
    )
    crop = steady.crop(area)
    # Thin strokes stand out from their surroundings; large bright areas do not.
    background = crop.filter(ImageFilter.MedianFilter(max(3, width // 50) | 1))
    strokes = ImageChops.subtract(crop, background).point(lambda v: min(255, max(0, v - 12) * 4))
    light = crop.point(lambda v: min(255, max(0, v - 110) * 4))
    alpha = Image.new("L", steady.size)
    alpha.paste(ImageChops.multiply(strokes, light), area[:2])
    layer = Image.new("RGBA", steady.size, (255, 255, 255, 0))
    layer.putalpha(alpha)
    return layer


def extract_titles(video: Path, folder: Path, duration: float, cuts: list[float]) -> list[dict]:
    """Save title_NN.png files in folder and return their timings."""
    if sys.platform != "darwin":
        return []
    with tempfile.TemporaryDirectory() as temp:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps={FPS}", f"{temp}/%05d.png"],
            capture_output=True, check=True,
        )
        frames = sorted(Path(temp).glob("*.png"))
        titles = []
        for found in track([title_blocks(_read_lines(frame)) for frame in frames]):
            start, end = found["frames"][0] / FPS, (found["frames"][-1] + 1) / FPS
            # Sampling is coarse, so snap to a nearby cut or to the video's ends.
            start = next((c for c in [0.0, *cuts] if abs(c - start) <= 0.3), start)
            end = next((c for c in [*cuts, duration] if abs(c - end) <= 0.3), end)
            name = f"title_{len(titles) + 1:02}.png"
            lift([frames[i] for i in found["frames"]], found["box"]).save(folder / name)
            titles.append({
                "id": len(titles) + 1, "text": found["text"], "image": name,
                "start": round(start, 3), "end": round(min(end, duration), 3),
            })
    return titles
