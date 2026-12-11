# Reel Template Studio: Plan

## Goal
Paste a reel link, learn its type and template, then make your own reel in that
template with your photos, videos and extra requests, through a UI.

## Flow
    link -> Analyzer -> template.json -> Builder <- your media + requests
                                            |
                                          UI preview -> export MP4

## Parts
**1. Analyzer** (link -> template)
- Code measures: duration, cut times, aspect ratio, beats.
- Claude judges from frames, transcript, caption and those measurements:
  reel type, scene roles, text style and placement, transitions.

**2. Template** (`template.json`, the contract between the two tools)
- Reel type, size, duration.
- Slots: start, end, photo or video, text, text position, transition.

**3. Builder** (template + your media -> MP4)
- Fill slots with your files; trim and crop to fit.
- Claude turns requests ("add a title", "make it faster") into template edits.
- `ffmpeg` renders. Claude edits the plan, it does not generate video.

**4. UI** (local web app)
- Paste link, review the template, drop in media, type requests, preview, export.
- Proposed: FastAPI backend with a simple web front end.

## Status
### Done
- [x] Initial plan
- [x] Project folder structure (`analyzer/`, `builder/`, `ui/`, `docs/`)
- [x] Virtual environment with `yt-dlp`, `pytest`, `ruff`
- [x] Reel link validation, with 7 passing unit tests
- [x] Download code written (`download.py`)

### To do
**Phase 1: Analyzer**
- [x] Test download on a real reel (worked without login on one public reel)
- [x] Accept a local video file as an alternative input
- [x] Install `ffmpeg`; extract frames and cut times
- [x] Basic `template.json` with slots and reference frames (no text or effects yet)
- [ ] Transcribe audio
- [ ] Claude analysis -> reel type and template
- [x] Command line entry point

**Phase 2: Builder**
- [ ] Define and validate the `template.json` format
- [x] Render photos and videos into slots (silent, white-flash transition)
- [ ] Text overlays and transitions (basic manual text and flash done)
- [ ] Apply user requests through Claude

**Phase 3: UI**
- [x] Backend API
- [x] Upload, template view, preview, export (typed change requests not built yet)
- [x] Named templates, saved-template menu with thumbnails, delete
- [x] HEIC photos, "reuse my photos", one photo in many slots, resolution choice (480p to 1440p)
- [x] Exports are not kept on disk: temporary file, then Download

**Phase 4: Editor** (`editor/`)
- [x] Stage 1: clip editor (frame, zoom, rotate, flip, trim, speed), before and after filling a slot
- [x] Stage 2: look (brightness, contrast, saturation, warmth, sharpen, blur, vignette, one-tap looks)
- [x] Stage 3: text, emoji and picture-sticker layers (12 fonts, outline, shadow, box, animations)
- [x] Stage 4: motion (zoom and pan) and 17 transitions between slots
- [x] Stage 5: sound (music, voice-over recording, reel audio, a video's own sound; volume, fades, timing)
- [x] Stage 6: whole-reel timeline (length, reorder, split, duplicate, delete, add slots and flashes)
- [ ] Live preview of transitions and layer animations (export-only today)
- [ ] Re-time original titles and added sounds when the timeline changes
- [ ] Undo and redo

## Limits and risks
- Instagram may block downloads, and automated downloading is against its terms.
- Templates are approximate: custom effects, fonts and filters may not be reproduced.
- The original footage is not copied into your reel. Using the reel's audio is optional
  and off by default; it belongs to its creator and Instagram may mute it.
- The Claude API is billed separately from a Claude.ai subscription.

## Open questions
- Just for you, or for other users too? (affects hosting, accounts, costs)
- Local app or hosted website?
