# reel-analyzer

Learn a reel's template and make your own reel with it.

**Status:** early development; makes a basic timing template; text, effects and audio are not analyzed yet. See [../docs/PLAN.md](../docs/PLAN.md).

## Setup
    brew install ffmpeg
    python3 -m venv .venv && source .venv/bin/activate
    pip install -e ".[dev]"
    cp .env.example .env   # add your API key

## Use
    python -m reel_analyzer "<reel link or video file>"

Writes `output/<id>/template.json` and one reference frame per slot.
