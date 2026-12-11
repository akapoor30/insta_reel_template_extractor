# reel-editor

Edits to a single photo or video before it goes into a reel slot: frame (zoom and position), rotate, flip, trim, speed, colour look, and text, emoji and picture layers.

It has two halves that follow the same rules, so the preview matches the export:

| Part | Where | Purpose |
|---|---|---|
| Export | `src/reel_editor/clip.py` | Checks an edit and turns it into ffmpeg steps |
| Screen | `web/` | React clip editor, the framed preview and the geometry the preview uses |

## The edit

```json
{ "rotate": 90, "flip": false, "zoom": 1.5, "panX": 0.2, "panY": 0,
  "trimStart": 0, "trimEnd": null, "speed": 1 }
```

Look settings are part of the same edit: `brightness` (-0.5 to 0.5), `contrast` (0.5 to 2), `saturation` (0 to 3), `warmth` (-1 to 1), `blur` (0 to 1), `sharpen` (0 to 2) and `vignette` (0 to 1). They default to no change. Colour is applied in RGB, with the same maths in the export (`look_filters`) and the preview (`web/edit.js`), so the colours match; vignette is approximate.

`rotate` is 0, 90, 180 or 270. `zoom` is 1 to 5. `panX` and `panY` run from -1 to 1 (0 is centred). `speed` is 0.25 to 4. `trimEnd: null` means the end of the clip.

## Timeline

`web/plan.js` holds the reel's arrangement: an ordered list of `{id, type, length, ref}` slots (`type` is `media` or `transition`, a white flash). It has pure functions for `resize`, `split`, `duplicate`, `insert`, `remove` and `moveTo`, and `layoutPlan` turns it into start and end times. `web/TimelineBar.jsx` draws it. The UI sends the arrangement as a `timeline` field and the server writes a template.json for that render, so everything else (clips, text, sounds, transitions) follows the slots. Test it with `node --test web/plan.test.js`.

## Motion and transitions

`motion` (`none`, `zoom-in`, `zoom-out`, `pan-left`, `pan-right`, `pan-up`, `pan-down`) and `motionAmount` (0.05 to 1) are part of the clip edit. The movement runs across the whole slot (`motion_filters`), before the look is applied, so vignette and text stay still.

A transition is `{"type": "fade", "duration": 0.4}` on the slot it leads into (`src/reel_editor/transitions.py`, 17 kinds built on ffmpeg's `xfade`). `blend` replaces the first moments of a slot with a blend from the last moments of the slot before, so every slot keeps its length and the audio stays in time.

## Sound

Each sound is `{"kind": "music" | "voice" | "reel" | "clip", "start", "offset", "volume" (0 to 2), "fadeIn", "fadeOut", "loop"}` plus its file. `start` is when it begins in the reel and `offset` how far into the file to skip. A video's own sound comes from its edit's `volume` (0 keeps it silent), with the clip's trim and speed applied. `prepare_audio` cuts every sound to a WAV and `mix_filter` mixes them with one ffmpeg step; the reel always ends with a 0.5 second fade. Screen: `web/SoundPanel.jsx` and `web/useMixPlayback.js`.

## Layers

Each slot can have any number of layers (up to 20) laid over its clip, in order:

```json
{ "id": "a1", "kind": "text", "text": "Happy Birthday", "font": "impact", "color": "#ffdd00",
  "size": 0.07, "x": 0.5, "y": 0.15, "rotation": 0, "outline": 0.5, "outlineColor": "#000000",
  "shadow": 0, "background": null, "bgOpacity": 0.6, "animation": "pop" }
```

`kind` is `text`, `emoji` (needs macOS) or `image` (a sticker picture). `size` is a share of the frame's width; `x` and `y` are the layer's centre as a share of the frame. `animation` is `none`, `fade`, `pop`, `slide-up` or `slide-left`. Python: `clean_layer`, `layer_picture` and `layers_filter` in `src/reel_editor/layers.py`. Screen: `web/LayerPanel.jsx` and `web/LayerView.jsx`.

## Use

    .venv/bin/pip install -e ".[dev]" && .venv/bin/pytest

Python: `clean_edit`, `frame_filter(edit, width, height)` and `prepare_clip(file, edit, folder, number)`. The builder calls these for every slot. The UI imports `web/` through the `@editor` alias set in `ui/frontend/vite.config.js`.

## Planned

See `../docs/PLAN.md`.
