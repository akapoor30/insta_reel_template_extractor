"""Local web API over the analyzer and builder."""

import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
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
from starlette.datastructures import UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parents[3]
TEMPLATES = ROOT / "analyzer" / "output"
RENDERS = ROOT / "ui" / "backend" / "output"
IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
VIDEOS = {".mp4", ".mov", ".m4v", ".webm"}
MAX_TITLE = 80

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


def _save_upload(upload: UploadFile, folder: Path, number: int) -> Path:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in IMAGES | VIDEOS:
        raise HTTPException(400, f"Unsupported file type: {upload.filename}")
    target = folder / f"{number:03}{suffix}"
    with target.open("wb") as file:
        shutil.copyfileobj(upload.file, file)
    if suffix in VIDEOS:
        return target
    # Apply the phone's rotation tag and convert HEIC, which ffmpeg may not read.
    try:
        with Image.open(target) as image:
            converted = folder / f"{number:03}_ready.png"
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


@app.post("/api/templates/{template_id}/render")
async def render_reel(template_id: str, request: Request) -> dict:
    """Fields per media slot: slot_<id> (file) and optional text_<id> (title)."""
    path, template = _load(template_id)
    form = await request.form()
    audio = None
    if form.get("use_audio") == "1":
        audio = path.parent / "audio.m4a"
        if not audio.is_file():
            raise HTTPException(400, "No saved audio. Make the template again from its link.")
    keep = [int(v) for v in str(form.get("keep_titles", "")).split(",") if v.isdecimal()]
    with tempfile.TemporaryDirectory() as temp:
        media, texts = [], []
        for slot in template["slots"]:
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
        name = f"{uuid.uuid4().hex}.mp4"
        try:
            await run_in_threadpool(render, path, media, RENDERS / name, texts, audio, 0.0, keep)
        except BuildError as error:
            raise HTTPException(400, str(error)) from error
    return {"video": f"/api/renders/{name}"}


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


@app.post("/api/renders/{name}/reveal")
def reveal_render(name: str) -> dict:
    """Show the finished video in Finder. The app runs on your own Mac."""
    path = _render_path(name)
    if sys.platform != "darwin":
        raise HTTPException(400, "Only available on a Mac.")
    subprocess.run(["open", "-R", str(path)], check=False)
    return {"path": str(path)}


app.mount("/", StaticFiles(directory=ROOT / "ui" / "frontend" / "dist", html=True, check_dir=False))
