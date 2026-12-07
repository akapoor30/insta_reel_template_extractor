# reel-builder

Fills a reel template with your images or videos and renders an MP4.

## Setup
    python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"

## Use
    .venv/bin/python -m reel_builder ../analyzer/output/<id>/template.json \
        first.jpg second.jpg -a song.mp3 --audio-start 30

Writes `output/reel.mp4`. Transitions are a plain white flash. Without `-a` the reel is silent.
Captions are optional (`-t`, once per slot).
