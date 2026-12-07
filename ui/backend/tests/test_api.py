"""Tests for the web API."""

import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main

HEADERS = {"X-Studio": "1"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    folder = tmp_path / "templates" / "demo"
    folder.mkdir(parents=True)
    slots = [{"id": 1, "start": 0, "end": 1, "type": "media"}]
    (folder / "template.json").write_text(
        json.dumps({"width": 180, "height": 320, "slots": slots})
    )
    monkeypatch.setattr(main, "TEMPLATES", folder.parent)
    monkeypatch.setattr(main, "RENDERS", tmp_path / "renders")
    return TestClient(main.app)


def test_upload_and_export(client):
    picture = io.BytesIO()
    Image.new("RGB", (200, 200), "red").save(picture, "JPEG")
    files = {"slot_1": ("a.jpg", picture.getvalue())}
    response = client.post("/api/templates/demo/render", files=files, headers=HEADERS)
    assert response.status_code == 200, response.text
    assert client.get(response.json()["video"]).status_code == 200


def test_missing_and_bad_files(client):
    url = "/api/templates/demo/render"
    assert client.post(url, headers=HEADERS).status_code == 400
    for name in ["a.txt", "broken.jpg"]:
        response = client.post(url, files={"slot_1": (name, b"x")}, headers=HEADERS)
        assert response.status_code == 400


def test_rejects_other_sites(client):
    assert client.post("/api/templates", json={"url": "x"}).status_code == 403
    assert client.get("/api/templates", headers={"Host": "evil.test"}).status_code == 400


@pytest.mark.parametrize(("title", "status"), [("Happy Birthday!", 200), ("x" * 81, 400)])
def test_titles(client, title, status):
    picture = io.BytesIO()
    Image.new("RGB", (200, 200), "red").save(picture, "PNG")
    response = client.post(
        "/api/templates/demo/render",
        files={"slot_1": ("a.png", picture.getvalue())},
        data={"text_1": title},
        headers=HEADERS,
    )
    assert response.status_code == status, response.text


def test_rename(client):
    url = "/api/templates/demo/name"
    assert client.post(url, json={"name": " Birthday "}, headers=HEADERS).status_code == 200
    assert client.get("/api/templates").json() == [{"id": "demo", "name": "Birthday"}]
    assert client.post(url, json={"name": "x" * 61}, headers=HEADERS).status_code == 422


def test_audio_requested_but_missing(client):
    response = client.post(
        "/api/templates/demo/render", data={"use_audio": "1"}, headers=HEADERS
    )
    assert response.status_code == 400
    assert client.get("/api/templates/demo/audio").status_code == 404


def test_delete(client):
    url = "/api/templates/demo/delete"
    assert client.post(url).status_code == 403
    assert client.post(url, headers=HEADERS).status_code == 200
    assert client.get("/api/templates").json() == []
    assert client.post(url, headers=HEADERS).status_code == 404


def test_preview_converts_heic(client):
    picture = io.BytesIO()
    Image.new("RGB", (800, 600), "red").save(picture, "HEIF")
    response = client.post(
        "/api/preview", files={"file": ("IMG_1.HEIC", picture.getvalue())}, headers=HEADERS
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(response.content)).size == (540, 405)
    bad = client.post("/api/preview", files={"file": ("x.heic", b"no")}, headers=HEADERS)
    assert bad.status_code == 400


def test_download_and_reveal(client, monkeypatch):
    main.RENDERS.mkdir(parents=True, exist_ok=True)
    name = "a" * 32 + ".mp4"
    (main.RENDERS / name).write_bytes(b"video")
    response = client.get(f"/api/renders/{name}/download")
    assert "attachment" in response.headers["content-disposition"]
    assert "reel.mp4" in response.headers["content-disposition"]
    opened = []
    monkeypatch.setattr(main.subprocess, "run", lambda command, **_: opened.append(command))
    monkeypatch.setattr(main.sys, "platform", "darwin")
    assert client.post(f"/api/renders/{name}/reveal", headers=HEADERS).status_code == 200
    assert opened == [["open", "-R", str(main.RENDERS / name)]]
    assert client.post("/api/renders/" + "b" * 32 + ".mp4/reveal", headers=HEADERS).status_code == 404
