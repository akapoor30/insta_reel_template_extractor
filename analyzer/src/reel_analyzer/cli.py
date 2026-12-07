"""Command line argument handling."""

import argparse
import sys
import tempfile
from pathlib import Path

from .download import download
from .exceptions import ReelAnalyzerError
from .pipeline import make_template


def main() -> None:
    parser = argparse.ArgumentParser(description="Make a template from a reel.")
    parser.add_argument("source", help="reel link or local video file")
    parser.add_argument("-o", "--output", type=Path, help="template folder")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as temp:
            local = Path(args.source)
            video = local if local.is_file() else download(args.source, Path(temp)).video
            folder = args.output or Path("output") / video.stem
            template = make_template(video, folder)
    except ReelAnalyzerError as error:
        sys.exit(f"Failed: {error}")
    print(f"{len(template['slots'])} slots, {template['duration']}s -> {folder}")
    for slot in template["slots"]:
        print(f"  {slot['id']}: {slot['start']}s - {slot['end']}s ({slot['type']})")
