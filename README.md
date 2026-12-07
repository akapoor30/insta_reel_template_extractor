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
- Your own title per slot, drawn with Pillow
- Photos and videos, including HEIC (iPhone) photos
- "Reuse my photos for empty slots" to fill a long template from a few files
- Phone-shaped preview with timing, titles and audio
- Drag a slot onto another to swap, Replace and Remove per slot
- Named templates, saved-templates menu with thumbnails, delete
- Export, Download, and Show in Finder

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
2. Press **Add photos or videos** to fill slots in order, or use **+ Add** on a slot. You can also drag files onto a slot.
3. Optionally type a title for a slot, tick which original titles to keep, and choose whether to use the reel's audio.
4. Press **Export reel**, then **Download** (or **Show in Finder**).

Exports are saved in `ui/backend/output/`. Exported videos are silent unless you tick the audio option; most people add music in Instagram when posting.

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
| `GET /api/templates/{id}/audio`, `/titles/{n}`, `/frames/{slot}` | Template assets |
| `POST /api/preview` | Turn a HEIC photo into a JPEG preview |
| `POST /api/templates/{id}/render` | Build a reel from uploaded media |
| `GET /api/renders/{name}` | Play an export |
| `GET /api/renders/{name}/download` | Download an export as `reel.mp4` |
| `POST /api/renders/{name}/reveal` | Show an export in Finder |

All POST requests must carry the header `X-Studio: 1`, and only the hosts `127.0.0.1` and `localhost` are accepted. This stops other websites from driving the local server.

## Development

```sh
# Analyzer, builder and backend tests
cd analyzer && .venv/bin/pytest
cd builder  && .venv/bin/pytest
cd ui/backend && .venv/bin/pytest
ruff check .

# Frontend with hot reload (backend must be running on port 8000)
cd ui/frontend && npm run dev
```

## Limits

- Only light-coloured text is lifted as a title. Emoji, coloured text and outlined text are not captured, and the odd banner or watermark can show up as a false title. Untick it in the titles list.
- Effects such as slow dissolves and zoom or mosaic transitions are not reproduced, and they can create a few extra slots.
- A title that fades in over the last cut may be missed.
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
| Download button does nothing | Use **Show in Finder**, or open the page in Chrome or Safari |
