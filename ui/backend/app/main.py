"""Local web API over the analyzer and builder."""

import io
import json
import re
import shutil
import tempfile
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
from pydantic import BaseModel, Field
from reel_analyzer.download import download
from reel_analyzer.exceptions import ReelAnalyzerError
from reel_analyzer.pipeline import make_template
from reel_builder.render import BuildError, render
from reel_editor import FONTS, TRANSITIONS, EditError, clean_edit, clean_transition
from starlette.datastructures import UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parents[3]
TEMPLATES = ROOT / "analyzer" / "output"
RENDERS = Path(tempfile.gettempdir()) / "reel-studio-renders"  # previews only; the download is the keeper
QUALITIES = {480, 720, 1080, 1440}
KEEP_SECONDS = 3600
IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
VIDEOS = {".mp4", ".mov", ".m4v", ".webm"}
SOUNDS = {".mp3", ".m4a", ".aac", ".wav", ".ogg", ".oga", ".opus", ".webm", ".flac", ".mp4", ".mov", ".caf"}
MAX_TITLE = 80
MAX_LAYERS = 20
MAX_TRACKS = 10
MAX_SLOTS = 300
MAX_SECONDS = 600

register_heif_opener()
app = FastAPI(title="Reel Template Studio")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.middleware("http")
async def own_page_only(request: Request, call_next):
    """Stop other websites from posting to this local server."""
    if request.method == "POST" and request.headers.get("x-studio") != "1":
        return JSONResponse({"detail": "Request not allowed."}, status_code=403)
    return await call_next(request)


class Link(BaseModel):
    url: str
    name: str = Field("", max_length=60)


class Name(BaseModel):
    name: str = Field(max_length=60)


def _load(template_id: str) -> tuple[Path, dict]:
    path = TEMPLATES / template_id / "template.json"
    if not re.fullmatch(r"[A-Za-z0-9_-]+", template_id) or not path.is_file():
        raise HTTPException(404, "Template not found.")
    return path, json.loads(path.read_text())


def _set_name(path: Path, name: str) -> None:
    template = json.loads(path.read_text())
    template["name"] = name
    path.write_text(json.dumps(template, indent=2))


@app.get("/api/templates")
def list_templates() -> list[dict]:
    found = sorted(TEMPLATES.glob("*/template.json"), key=lambda p: p.stat().st_mtime)
    return [
        {"id": p.parent.name, "name": json.loads(p.read_text()).get("name", "")}
        for p in reversed(found)
    ]


@app.post("/api/templates")
def create_template(link: Link) -> dict:
    try:
        with tempfile.TemporaryDirectory() as temp:
            video = download(link.url, Path(temp)).video
            folder = TEMPLATES / video.stem
            saved = folder / "template.json"
            old = json.loads(saved.read_text()).get("name", "") if saved.is_file() else ""
            make_template(video, folder)
            _set_name(saved, link.name.strip() or old)
    except ReelAnalyzerError as error:
        raise HTTPException(400, str(error)) from error
    return {"id": video.stem}


@app.get("/api/templates/{template_id}")
def get_template(template_id: str) -> dict:
    return _load(template_id)[1]


@app.post("/api/templates/{template_id}/name")
def rename_template(template_id: str, body: Name) -> dict:
    """An empty name goes back to showing the reel id."""
    path, _ = _load(template_id)
    _set_name(path, body.name.strip())
    return {"id": template_id, "name": body.name.strip()}


@app.post("/api/templates/{template_id}/delete")
def delete_template(template_id: str) -> dict:
    """Remove the template's folder. Exported videos are kept."""
    path, _ = _load(template_id)
    shutil.rmtree(path.parent)
    return {"id": template_id}


@app.get("/api/templates/{template_id}/titles/{number}")
def get_title(template_id: str, number: int) -> FileResponse:
    image = _load(template_id)[0].parent / f"title_{number:02}.png"
    if not image.is_file():
        raise HTTPException(404, "Title not found.")
    return FileResponse(image)


@app.get("/api/templates/{template_id}/audio")
def get_audio(template_id: str) -> FileResponse:
    audio = _load(template_id)[0].parent / "audio.m4a"
    if not audio.is_file():
        raise HTTPException(404, "This template has no audio.")
    return FileResponse(audio, media_type="audio/mp4")


@app.get("/api/templates/{template_id}/frames/{slot}")
def get_frame(template_id: str, slot: int) -> FileResponse:
    path, _ = _load(template_id)
    frame = path.parent / f"slot_{slot:02}.jpg"
    if not frame.is_file():
        raise HTTPException(404, "Frame not found.")
    return FileResponse(frame)


def _save_upload(upload: UploadFile, folder: Path, number: int | str) -> Path:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in IMAGES | VIDEOS:
        raise HTTPException(400, f"Unsupported file type: {upload.filename}")
    target = folder / f"slot_{number}{suffix}"
    with target.open("wb") as file:
        shutil.copyfileobj(upload.file, file)
    if suffix in VIDEOS:
        return target
    # Apply the phone's rotation tag and convert HEIC, which ffmpeg may not read.
    try:
        with Image.open(target) as image:
            converted = folder / f"slot_{number}_ready.png"
            ImageOps.exif_transpose(image).convert("RGB").save(converted)
    except OSError as error:
        raise HTTPException(400, f"Could not read image: {upload.filename}") from error
    return converted


@app.post("/api/preview")
async def preview(request: Request) -> Response:
    """A small JPEG of an uploaded photo, for formats browsers cannot show (HEIC)."""
    upload = (await request.form()).get("file")
    if not isinstance(upload, UploadFile):
        raise HTTPException(400, "No file.")
    try:
        with Image.open(upload.file) as image:
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((540, 960))
            out = io.BytesIO()
            image.save(out, "JPEG", quality=85)
    except OSError as error:
        raise HTTPException(400, f"Could not read image: {upload.filename}") from error
    return Response(out.getvalue(), media_type="image/jpeg")


@app.get("/api/fonts")
def list_fonts() -> list[dict]:
    """Fonts offered for titles, with the CSS family the preview uses."""
    return [{"id": key, "label": label, "css": css} for key, (label, css, _) in FONTS.items()]


@app.get("/api/transitions")
def list_transitions() -> list[dict]:
    """Ways to blend one slot into the next."""
    return [{"id": key, "label": label} for key, (label, _) in TRANSITIONS.items()]


@app.post("/api/templates/{template_id}/render")
async def render_reel(template_id: str, request: Request) -> dict:
    """Fields per media slot: slot_<id> (file) and optional text_<id> (title)."""
    path, template = _load(template_id)
    form = await request.form()
    audio = None
    if form.get("use_audio") == "1" and not form.get("audio_tracks"):
        audio = path.parent / "audio.m4a"
        if not audio.is_file():
            raise HTTPException(400, "No saved audio. Make the template again from its link.")
    keep = [int(v) for v in str(form.get("keep_titles", "")).split(",") if v.isdecimal()]
    with tempfile.TemporaryDirectory() as temp:
        media, texts, styles, edits, stacks, blends = [], [], [], [], [], []
        tracks = _read_tracks(form, path.parent, Path(temp))
        timeline = _read_timeline(form, template)
        for slot in timeline:
            if slot["type"] != "media":
                continue
            upload = form.get(f"slot_{slot['id']}")
            if not isinstance(upload, UploadFile):
                raise HTTPException(400, f"Slot {slot['id']} has no file.")
            media.append(_save_upload(upload, Path(temp), slot["id"]))
            text = form.get(f"text_{slot['id']}", "")
            if not isinstance(text, str) or len(text) > MAX_TITLE:
                raise HTTPException(400, f"Titles can be up to {MAX_TITLE} characters.")
            texts.append(text.strip())
            font = form.get(f"font_{slot['id']}", "classic")
            color = form.get(f"color_{slot['id']}", "#ffffff")
            if font not in FONTS or not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise HTTPException(400, f"Slot {slot['id']} has an unknown font or colour.")
            styles.append({"font": font, "color": color})
            stacks.append(_read_layers(form, slot["id"], Path(temp)))
            raw_blend = form.get(f"transition_{slot['id']}")
            try:
                blends.append(clean_transition(json.loads(raw_blend)) if isinstance(raw_blend, str) and raw_blend else None)
            except (ValueError, EditError, AttributeError) as error:
                raise HTTPException(400, f"Slot {slot['id']} has a bad transition: {error}") from error
            raw = form.get(f"edit_{slot['id']}")
            try:
                edits.append(clean_edit(json.loads(raw)) if isinstance(raw, str) and raw else None)
            except (ValueError, EditError, AttributeError) as error:
                raise HTTPException(400, f"Slot {slot['id']} has a bad edit: {error}") from error
        reel = _write_template(path, template, timeline, keep, Path(temp))
        quality = form.get("quality", "")
        if quality and (not str(quality).isdecimal() or int(str(quality)) not in QUALITIES):
            raise HTTPException(400, "Choose 480p, 720p, 1080p or 1440p.")
        _clean_renders()
        name = f"{uuid.uuid4().hex}.mp4"
        try:
            await run_in_threadpool(
                render, reel, media, RENDERS / name, texts, audio, 0.0, keep, int(quality) if quality else None, styles, edits, stacks, blends, tracks
            )
        except BuildError as error:
            raise HTTPException(400, str(error)) from error
    return {"video": f"/api/renders/{name}"}


def _read_timeline(form, template: dict) -> list[dict]:
    """The reel's slots in order: {id, type, length}. Without a `timeline` field, the template's own."""
    raw = form.get("timeline")
    if not isinstance(raw, str) or not raw:
        return [
            {"id": str(slot["id"]), "type": slot["type"], "length": slot["end"] - slot["start"]}
            for slot in template["slots"]
        ]
    try:
        items = json.loads(raw)
        if not isinstance(items, list) or not 0 < len(items) <= MAX_SLOTS:
            raise ValueError(f"A reel has between 1 and {MAX_SLOTS} slots.")
        seen = set()
        out = []
        for item in items:
            key, kind, length = str(item["id"]), item["type"], float(item["length"])
            if not re.fullmatch(r"[A-Za-z0-9_-]+", key) or key in seen or kind not in ("media", "transition"):
                raise ValueError("A slot is malformed.")
            if not 0.1 <= length <= 60:
                raise ValueError("A slot lasts between 0.1 and 60 seconds.")
            seen.add(key)
            out.append({"id": key, "type": kind, "length": length})
        if not any(item["type"] == "media" for item in out):
            raise ValueError("The reel needs at least one photo or video slot.")
        if sum(item["length"] for item in out) > MAX_SECONDS:
            raise ValueError("The reel is too long.")
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(400, f"Bad timeline: {error}") from error
    return out


def _write_template(path: Path, template: dict, timeline: list[dict], keep: list[int], folder: Path) -> Path:
    """A template.json for this render, with the slots as arranged. Kept title pictures are copied beside it."""
    slots, clock = [], 0.0
    for number, item in enumerate(timeline, start=1):
        slots.append({
            "id": number, "start": round(clock, 4), "end": round(clock + item["length"], 4), "type": item["type"],
            "accepts": ["image", "video"] if item["type"] == "media" else [],
        })
        clock += item["length"]
    titles = [t for t in template.get("titles", []) if t["id"] in keep]
    for title in titles:
        source = path.parent / title["image"]
        if not source.is_file():
            raise HTTPException(400, "A title picture is missing. Make the template again.")
        shutil.copy(source, folder / title["image"])
    target = folder / "template.json"
    target.write_text(json.dumps({**template, "slots": slots, "duration": clock, "titles": titles}))
    return target


def _save_sticker(upload: UploadFile, folder: Path, key: str) -> Path:
    """Keep a sticker's see-through parts, which the photo upload would flatten."""
    target = folder / f"sticker_{key}.png"
    try:
        with Image.open(upload.file) as picture:
            ImageOps.exif_transpose(picture).convert("RGBA").save(target)
    except OSError as error:
        raise ValueError(f"Could not read sticker: {upload.filename}") from error
    return target


def _read_layers(form, slot_id: int | str, folder: Path) -> list[dict]:
    """The text, emoji and sticker layers of one slot, with sticker pictures saved to `folder`."""
    raw = form.get(f"layers_{slot_id}")
    if not isinstance(raw, str) or not raw:
        return []
    try:
        items = json.loads(raw)
        if not isinstance(items, list) or len(items) > MAX_LAYERS:
            raise ValueError(f"Slot {slot_id} can have up to {MAX_LAYERS} layers.")
        for item in items:
            item.pop("path", None)  # only the server decides where a picture lives
            if item.get("kind") == "image":
                key = str(item.get("id", ""))
                upload = form.get(f"sticker_{key}")
                if not re.fullmatch(r"[A-Za-z0-9_-]+", key) or not isinstance(upload, UploadFile):
                    raise ValueError("A sticker is missing its picture.")
                item["path"] = str(_save_sticker(upload, folder, key))
    except (ValueError, AttributeError, TypeError) as error:
        raise HTTPException(400, f"Slot {slot_id} has bad layers: {error}") from error
    return items


def _read_tracks(form, template_folder: Path, folder: Path) -> list[dict]:
    """Sounds to mix: music, voice-over and the reel's own audio, with uploads saved to `folder`."""
    raw = form.get("audio_tracks")
    if not isinstance(raw, str) or not raw:
        return []
    try:
        items = json.loads(raw)
        if not isinstance(items, list) or len(items) > MAX_TRACKS:
            raise ValueError(f"Use at most {MAX_TRACKS} sounds.")
        for item in items:
            item.pop("path", None)
            if item.get("kind") == "reel":
                original = template_folder / "audio.m4a"
                if not original.is_file():
                    raise ValueError("No saved audio. Make the template again from its link.")
                item["path"] = str(original)
                continue
            key = str(item.get("id", ""))
            upload = form.get(f"track_{key}")
            if not re.fullmatch(r"[A-Za-z0-9_-]+", key) or not isinstance(upload, UploadFile):
                raise ValueError("A sound is missing its file.")
            suffix = Path(upload.filename or "").suffix.lower()
            if suffix not in SOUNDS:
                raise ValueError(f"Unsupported sound file: {upload.filename}")
            target = folder / f"track_{key}{suffix}"
            with target.open("wb") as file:
                shutil.copyfileobj(upload.file, file)
            item["path"] = str(target)
    except (ValueError, AttributeError, TypeError) as error:
        raise HTTPException(400, f"Bad sounds: {error}") from error
    return items


def _clean_renders() -> None:
    """Exports live in the temp folder only as long as it takes to play and download them."""
    RENDERS.mkdir(parents=True, exist_ok=True)
    for old in RENDERS.glob("*.mp4"):
        if time.time() - old.stat().st_mtime > KEEP_SECONDS:
            old.unlink(missing_ok=True)


def _render_path(name: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}\.mp4", name) or not (RENDERS / name).is_file():
        raise HTTPException(404, "Video not found.")
    return RENDERS / name


@app.get("/api/renders/{name}")
def get_render(name: str) -> FileResponse:
    return FileResponse(_render_path(name), media_type="video/mp4")


@app.get("/api/renders/{name}/download")
def download_render(name: str) -> FileResponse:
    """Same video, but marked as a file to save, for browsers that ignore link hints."""
    return FileResponse(_render_path(name), media_type="video/mp4", filename="reel.mp4")


app.mount("/", StaticFiles(directory=ROOT / "ui" / "frontend" / "dist", html=True, check_dir=False))
