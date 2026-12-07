"""Command line entry point."""

import argparse
import sys
from pathlib import Path

from .render import BuildError, render


def main() -> None:
    parser = argparse.ArgumentParser(description="Fill a reel template with your media.")
    parser.add_argument("template", type=Path, help="template.json")
    parser.add_argument("media", type=Path, nargs="+", help="images or videos, in slot order")
    parser.add_argument("-t", "--text", action="append", default=[], help="repeat per slot")
    parser.add_argument("-a", "--audio", type=Path, help="music file you supply")
    parser.add_argument("--audio-start", type=float, default=0.0, help="seconds into the song")
    parser.add_argument("-o", "--output", type=Path, default=Path("output/reel.mp4"))
    args = parser.parse_args()
    try:
        render(args.template, args.media, args.output, args.text, args.audio, args.audio_start)
    except BuildError as error:
        sys.exit(f"Failed: {error}")
    print(f"Saved {args.output}")


main()
