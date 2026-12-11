"""Turn a video into a template with one slot per scene."""

import itertools
import json
from pathlib import Path

from .media import extract_audio, find_cuts, probe, save_frame
from .titles import extract_titles


def _strongest_only(events: list[tuple[float, float]], radius: float) -> list[tuple[float, float]]:
    """One event per change: the strongest, with weaker ones close by dropped."""
    kept: list[tuple[float, float]] = []
    for time, score in sorted(events, key=lambda event: -event[1]):
        if all(abs(time - other) > radius for other, _ in kept):
            kept.append((time, score))
    return sorted(kept)


def _rhythmic(times: list[float]) -> list[bool]:
    """Mark changes that repeat at a steady pace, like a beat-synced photo flip."""
    gaps = [b - a for a, b in itertools.pairwise(times)]

    def alike(first: int, second: int) -> bool:
        if first < 0 or second >= len(gaps):
            return False
        a, b = gaps[first], gaps[second]
        return 0.15 <= a <= 1.2 and 0.15 <= b <= 1.2 and 0.7 <= a / b <= 1.43

    # Three similar gaps in a row, one of them next to the change, make a rhythm.
    return [
        any(alike(j, j + 1) and alike(j + 1, j + 2) for j in range(i - 3, i + 1))
        for i in range(len(times))
    ]


def build_slots(
    duration: float,
    cuts: list[tuple[float, float] | float],
    shortest: float = 0.09,
    short: float = 0.3,
    sure: float = 0.45,
    clear: float = 0.2,
    faint: float = 0.06,
) -> list[dict]:
    """Split the video at the cuts.

    - A cut at least `clear` strong is taken, unless it leaves a section under `short`;
      then it must be at least `sure` strong. This keeps flickers right after a real
      cut out, but allows rapid photo montages.
    - A fainter cut (at least `faint`) is taken only when changes arrive at a steady
      pace several times in a row, as in a photo flip where pictures blend.
    """
    events = _strongest_only([(c, 1.0) if isinstance(c, float) else c for c in cuts], 0.08)
    events = [event for event in events if event[1] >= faint]
    rhythm = _rhythmic([time for time, _ in events])
    edges = [0.0]
    for (time, score), steady in zip(events, rhythm, strict=True):
        gap = time - edges[-1]
        if gap < shortest or duration - time < shortest:
            continue
        if score >= clear and (gap >= short or score >= sure) or score < clear and steady:
            edges.append(time)
    edges.append(duration)
    lengths = [end - start for start, end in itertools.pairwise(edges)]
    slots = []
    for i, (start, end) in enumerate(itertools.pairwise(edges), start=1):
        # A lone short section between long ones is a flash or wipe, not room for media.
        neighbours = lengths[max(0, i - 2) : i - 1] + lengths[i : i + 1]
        short = lengths[i - 1] < 0.6 and all(length >= 0.6 for length in neighbours)
        slots.append(
            {
                "id": i,
                "start": round(start, 3),
                "end": round(end, 3),
                "type": "transition" if short else "media",
                "accepts": [] if short else ["image", "video"],
            }
        )
    return slots


def make_template(video: Path, folder: Path) -> dict:
    """Write template.json, a reference frame per slot and the audio into folder."""
    duration, width, height = probe(video)
    cuts = find_cuts(video)
    slots = build_slots(duration, cuts)
    folder.mkdir(parents=True, exist_ok=True)
    for slot in slots:
        slot["reference"] = f"slot_{slot['id']:02}.jpg"
        middle = (slot["start"] + slot["end"]) / 2
        save_frame(video, middle, folder / slot["reference"])
    template = {
        "version": 1,
        "width": width,
        "height": height,
        "duration": round(duration, 3),
        "slots": slots,
    }
    if extract_audio(video, folder / "audio.m4a"):
        template["audio"] = "audio.m4a"
    template["titles"] = extract_titles(video, folder, duration, [time for time, _ in cuts])
    (folder / "template.json").write_text(json.dumps(template, indent=2))
    return template
