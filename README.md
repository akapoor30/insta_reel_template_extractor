# Reel Template Studio

Turn any public Instagram reel into a reusable **template**, then drop in your own photos and videos to make a new reel with the same timing, flash transitions and (optionally) the same on-screen titles and audio.

Everything runs locally on your Mac. Nothing is uploaded anywhere except the request to Instagram for the reel you paste.

## How it works

```
reel link ──► Analyzer ──► template.json + frames + titles + audio
                                   │
          your photos / videos ────┤
                                   ▼
                          Builder ──► reel.mp4
                                   ▲
                                   └── UI (React + FastAPI) drives both
```

1. **Analyzer** downloads the reel (no login), finds the scene cuts and writes a template of media slots and transitions. It also extracts the audio and lifts on-screen titles as transparent PNGs.
2. **Builder** renders your media into those slots with ffmpeg.
3. **UI** wraps both: paste a link, pick a template, fill slots, export.

## Features

- Download a public reel from its link, without logging in
- Scene-cut detection, including fast montages with rhythmic cuts (72-slot reels work)
- White flash transitions are kept as their own slots
- Original on-screen titles extracted and optionally kept (light text only)
- Original audio extracted and optionally used
- Text, emoji and picture stickers on every slot, any number per slot: 12 fonts, colour, size, rotation, outline, shadow, background box and animations (fade, pop, slide). Drag them into place; the preview matches the export
- Photos and videos, including HEIC (iPhone) photos
- Clip editor for every photo or video, before or after it goes into a slot: drag to frame it, zoom up to 5x, rotate, flip, trim a video and change its speed, plus a Look tab with brightness, contrast, saturation, warmth, sharpen, blur, vignette and one-tap looks (Vivid, Warm, Cool, Fade, B&W, Noir, Vintage). The preview matches the export (vignette is approximate)
- "Reuse my photos for empty slots" to fill a long template from a few files
- Motion on any clip (zoom in or out, pan in four directions, with a strength control) and 17 transitions between slots (fade, dissolve, dips, slides, wipes, circles, zoom, pixelate and more), each with its own length
- Sound mixer: your own music, a voice-over recorded in the page, the original reel's audio and each video's own sound, with volume (up to 200%), fade in and out, start time, skip-ahead and repeat for each. The preview plays the mix
- Whole-reel timeline along a time ruler: drag a slot's edge to change its length, drag slots to reorder, split, duplicate, delete, add empty slots or white flashes, zoom, and reset to the template's own arrangement. Slots can be edited again at any time, before or after assembly
- Phone-shaped preview with timing, titles and audio
- Drag a slot onto another to swap, Replace and Remove per slot
- Named templates, saved-templates menu with thumbnails, delete
- Choose the resolution (480p to 1440p), then export and download
- Use one photo in many slots, in a row or alternating

## Requirements

- macOS (title detection uses the built-in Vision framework; the rest works elsewhere, but without title extraction)
- Python 3.10 or newer
- Node.js 18 or newer and npm
- ffmpeg (includes ffprobe): `brew install ffmpeg`

## Quick start

From this folder:

```sh
./ui/run.sh
```

Then open <http://127.0.0.1:8000>.

The script installs frontend packages, builds the frontend, creates the backend virtual environment on first run, and starts the server. It listens on `127.0.0.1` only, so nothing else on your network can reach it. Stop it with `Ctrl+C`.

### Use it

1. Paste a reel link, optionally give it a name, and press **Make template**. Or pick a saved one from the menu.
2. Change the shape of the reel on the **Timeline** bar if you like: drag a slot's right edge to change its length, drag slots to reorder, press **✂ Split**, **Duplicate**, **Delete**, **+ Slot** or **+ Flash**. The export follows what you arranged.
3. Press **Add photos or videos** to fill slots in order, or use **+ Add** on a slot. You can also drag files onto a slot.
4. To edit a clip, press **Edit** under its slot (or **✎ Edit slot N**), or **✎ Edit a file first** to edit a file before it goes into a slot. Zoom, drag, rotate, flip, and for videos trim and change speed. The Look tab has colour sliders and one-tap looks, and the Motion tab adds a slow zoom or pan. Click the small marker between two slots to choose a transition.
5. Press **Aa Text & stickers** (or the **Text** tab of the clip editor) to add text, emoji or stickers, drag them into place and style them. Tick which original titles to keep.
6. Add sound under **Sound**: **+ Music**, **● Voice-over** or **+ Reel audio**.
7. Choose a resolution, press **Export reel**, then **Download**.

Exports are not kept. The finished video is held in your system's temporary folder only so you can play it and press **Download** (it is removed after an hour); the downloaded file is the only copy. Choose the resolution (480p, 720p, 1080p or 1440p) before exporting. Exported videos are silent unless you add sound in the Sound section; most people add music in Instagram when posting.

## Command line

The tools also work without the UI.

```sh
# 1. Make a template from a link (or a local video file)
cd analyzer
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m reel_analyzer "https://www.instagram.com/reel/XXXXXXXXXXX/"
# writes analyzer/output/<id>/

# 2. Build a reel from it
cd ../builder
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m reel_builder ../analyzer/output/<id>/template.json photo1.jpg photo2.jpg clip.mp4 -o my_reel.mp4
```

Builder options: `-t` (title text; repeat it once per slot), `-a` (an audio file, for example the template's `audio.m4a`), `--audio-start` (seconds into the audio), `-o` (output file). Run `python -m reel_builder --help` for the full list.

## Project layout

| Folder | Purpose |
|---|---|
| `analyzer/` | Link or video to template (`reel_analyzer` package): download, cut detection, titles, audio |
| `builder/` | Template plus your media to MP4 (`reel_builder` package) |
| `editor/` | Clip editing: frame, rotate, flip, trim, speed (`reel_editor` package and the React editor in `editor/web/`). See [editor/README.md](editor/README.md) |
| `ui/backend/` | FastAPI app that serves the API, the built frontend and the renders |
| `ui/frontend/` | React and Vite interface |
| `docs/` | [PLAN.md](docs/PLAN.md): roadmap and what is done |

Saved templates live in `analyzer/output/<id>/`. Each folder holds:

| File | Meaning |
|---|---|
| `template.json` | Size, duration, slots, titles, audio file name, optional name |
| `slot_01.jpg`, ... | One reference frame per slot |
| `title_01.png`, ... | Transparent PNG for each detected title |
| `audio.m4a` | The reel's audio, if it had any |

### template.json

```json
{
  "version": 1,
  "name": "welcome_reel",
  "width": 720, "height": 1280, "duration": 24.332,
  "slots": [
    { "id": 1, "start": 0.0, "end": 5.9, "type": "media", "accepts": ["image", "video"], "reference": "slot_01.jpg" }
  ],
  "audio": "audio.m4a",
  "titles": [ { "id": 1, "text": "Imagine kyu?", "image": "title_01.png", "start": 0.0, "end": 5.9 } ]
}
```
Flash transitions appear as slots with `"type": "transition"`.

## How the analysis works

- **Download:** yt-dlp fetches the public reel. Browser cookies are not used by default.
- **Cuts:** ffmpeg scene detection scores every frame change. Strong cuts are accepted. Faint cuts are accepted only when they form a steady rhythm (three similar gaps in a row), which catches fast montages without inventing cuts. The shortest slot is 0.1 seconds. A very short section between two long ones becomes a white-flash transition.
- **Titles:** frames are read five times a second with macOS Vision OCR. Text is tracked across frames, and the pixels of the lettering are lifted into a transparent PNG so the original look is kept. Start and end times snap to nearby cuts.
- **Build:** each slot is scaled and cropped to fill the 9:16 frame at 30 fps. Images are held for the slot's length, and videos are looped or trimmed to fit. Titles are overlaid only during their window, and the audio is trimmed and faded out over 0.5 seconds.

## API (UI backend)

| Method and path | Purpose |
|---|---|
| `GET /api/templates` | List saved templates |
| `POST /api/templates` | Make a template from `url` and optional `name` |
| `GET /api/templates/{id}` | One template |
| `POST /api/templates/{id}/name` | Rename |
| `POST /api/templates/{id}/delete` | Delete |
| `GET /api/fonts`, `GET /api/transitions` | Fonts and transition kinds on offer |
| `GET /api/templates/{id}/audio`, `/titles/{n}`, `/frames/{slot}` | Template assets |
| `POST /api/preview` | Turn a HEIC photo into a JPEG preview |
| `POST /api/templates/{id}/render` | Build a reel from uploaded media (`quality`: 480, 720, 1080 or 1440; optional `edit_<id>`, `layers_<id>` and `transition_<id>` JSON per slot, `timeline` JSON for the arrangement of slots, `audio_tracks` JSON for the sounds with a `track_<id>` file each, plus `sticker_<layer id>` picture files) |
| `GET /api/renders/{name}` | Play an export |
| `GET /api/renders/{name}/download` | Download an export as `reel.mp4` |

All POST requests must carry the header `X-Studio: 1`, and only the hosts `127.0.0.1` and `localhost` are accepted. This stops other websites from driving the local server.

## Development

```sh
# Analyzer, editor, builder and backend tests
cd analyzer && .venv/bin/pytest
cd editor   && .venv/bin/pytest
cd builder  && .venv/bin/pytest
cd ui/backend && .venv/bin/pytest
node --test editor/web/plan.test.js   # timeline arrangement logic
ruff check .

# Frontend with hot reload (backend must be running on port 8000)
cd ui/frontend && npm run dev
```

## Limits

- Only light-coloured text is lifted as a title. Emoji, coloured text and outlined text are not captured, and the odd banner or watermark can show up as a false title. Untick it in the titles list.
- Effects such as slow dissolves and zoom or mosaic transitions are not reproduced, and they can create a few extra slots.
- A title that fades in over the last cut may be missed.
- A video's own sound is not used; only the reel's audio is. Transitions and layer animations show only in the export, not the preview. A transition blends the end of the slot before into the start of the next one, so for a video it replays the last moments of the previous slot.
- Title extraction needs macOS.
- Only public reels work. Private accounts and removed reels fail with a clear message.
- Not built yet: Claude-based analysis of the reel type, and typed change requests. See [docs/PLAN.md](docs/PLAN.md).

## Responsible use

- Use this for your own reels and personal projects. Instagram's terms restrict automated downloading, so keep the volume low and do not scrape accounts.
- The footage, titles and audio of a reel belong to its creator. Reusing the audio is opt-in, and Instagram may mute it when you post.
- The tool does not log in to Instagram, so your account is not involved.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ffmpeg not found` | `brew install ffmpeg` |
| Download of a reel fails | Check that the link is public and opens in a private browser window; update yt-dlp with `pip install -U yt-dlp` |
| Page looks old after an update | Hard refresh with Cmd+Shift+R |
| Port 8000 already in use | Stop the old server, or run uvicorn on another port |
| HEIC photo has no preview | Wait a moment; the server converts it. The export still works |
| Download button does nothing | Open the page in Chrome or Safari. The export is only kept for an hour |
