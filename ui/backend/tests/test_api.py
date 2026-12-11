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


def test_download_is_an_attachment(client):
    main.RENDERS.mkdir(parents=True, exist_ok=True)
    name = "a" * 32 + ".mp4"
    (main.RENDERS / name).write_bytes(b"video")
    response = client.get(f"/api/renders/{name}/download")
    assert "attachment" in response.headers["content-disposition"]
    assert "reel.mp4" in response.headers["content-disposition"]
    assert client.post(f"/api/renders/{name}/reveal", headers=HEADERS).status_code in (404, 405)


def test_old_renders_are_cleaned_up(client):
    main.RENDERS.mkdir(parents=True, exist_ok=True)
    old, fresh = main.RENDERS / ("c" * 32 + ".mp4"), main.RENDERS / ("d" * 32 + ".mp4")
    old.write_bytes(b"x"), fresh.write_bytes(b"x")
    import os
    os.utime(old, (0, 0))
    main._clean_renders()
    assert not old.exists() and fresh.exists()


def test_fonts_are_listed(client):
    fonts = client.get("/api/fonts").json()
    assert {"id": "classic", "label": "Classic", "css": "sans-serif"} in fonts


def _photo(kind="JPEG"):
    picture = io.BytesIO()
    Image.new("RGB", (200, 200), "red").save(picture, kind)
    return picture.getvalue()


@pytest.mark.parametrize(
    ("layers", "status"),
    [
        ([{"id": "a", "kind": "text", "text": "Hi", "animation": "pop"}, {"id": "b", "kind": "emoji", "text": "🎉"}], 200),
        ([{"id": "a", "kind": "text", "text": "Hi", "color": "red"}], 400),
        ([{"id": "a", "kind": "image"}], 400),  # a sticker with no picture
        ([{"id": "a", "kind": "text", "text": "Hi"}] * 21, 400),
        ("not json", 400),
    ],
)
def test_layers(client, layers, status):
    import json
    data = {"layers_1": layers if isinstance(layers, str) else json.dumps(layers)}
    response = client.post(
        "/api/templates/demo/render", files={"slot_1": ("a.jpg", _photo())}, data=data, headers=HEADERS
    )
    assert response.status_code == status, response.text


def test_sticker_upload(client):
    import json
    sticker = io.BytesIO()
    Image.new("RGBA", (50, 50), (0, 255, 0, 128)).save(sticker, "PNG")
    layers = json.dumps([{"id": "s1", "kind": "image", "size": 0.3, "path": "/etc/passwd"}])
    response = client.post(
        "/api/templates/demo/render",
        files={"slot_1": ("a.jpg", _photo()), "sticker_s1": ("s.png", sticker.getvalue())},
        data={"layers_1": layers},
        headers=HEADERS,
    )
    assert response.status_code == 200, response.text


@pytest.mark.parametrize(
    ("blend", "status"),
    [({"type": "fade", "duration": 0.3}, 200), ({"type": "spin"}, 400), ({"type": "fade", "duration": 9}, 400)],
)
def test_transitions_and_motion(client, blend, status):
    import json
    response = client.post(
        "/api/templates/demo/render", files={"slot_1": ("a.jpg", _photo())}, headers=HEADERS,
        data={"transition_1": json.dumps(blend), "edit_1": json.dumps({"motion": "zoom-in", "motionAmount": 0.3})},
    )
    assert response.status_code == status, response.text
    names = [item["id"] for item in client.get("/api/transitions").json()]
    assert "fade" in names and "none" in names


def _tone():
    import subprocess
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as folder:
        wav = Path(folder) / "t.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", str(wav)], check=True)
        return wav.read_bytes()


def test_music_track_upload(client):
    import json
    tracks = [{"id": "m1", "kind": "music", "volume": 0.8, "fadeOut": 0.5, "loop": True}]
    response = client.post(
        "/api/templates/demo/render",
        files={"slot_1": ("a.jpg", _photo()), "track_m1": ("song.wav", _tone())},
        data={"audio_tracks": json.dumps(tracks)}, headers=HEADERS,
    )
    assert response.status_code == 200, response.text


@pytest.mark.parametrize(
    "tracks",
    [
        [{"id": "m2", "kind": "music"}],  # no file sent
        [{"id": "../x", "kind": "music"}],
        [{"id": "m1", "kind": "music", "volume": 5}],
        [{"id": "r", "kind": "reel"}],  # the demo template has no saved audio
        "nope",
    ],
)
def test_bad_tracks(client, tracks):
    import json
    data = {"audio_tracks": tracks if isinstance(tracks, str) else json.dumps(tracks)}
    response = client.post(
        "/api/templates/demo/render", files={"slot_1": ("a.jpg", _photo()), "track_m1": ("s.wav", _tone())},
        data=data, headers=HEADERS,
    )
    assert response.status_code == 400, response.text


@pytest.mark.parametrize(
    ("timeline", "status"),
    [
        ([{"id": "a", "type": "media", "length": 1.5}, {"id": "w", "type": "transition", "length": 0.2},
          {"id": "n1", "type": "media", "length": 0.5}], 200),
        ([{"id": "a", "type": "media", "length": 0.01}], 400),
        ([{"id": "a", "type": "media", "length": 1}, {"id": "a", "type": "media", "length": 1}], 400),
        ([{"id": "a", "type": "transition", "length": 1}], 400),
        ([{"id": "../a", "type": "media", "length": 1}], 400),
        ([], 400),
        ("nope", 400),
    ],
)
def test_timeline(client, timeline, status):
    import json
    files = {f"slot_{key}": (f"{key}.jpg", _photo()) for key in ("a", "n1")}
    data = {"timeline": timeline if isinstance(timeline, str) else json.dumps(timeline)}
    response = client.post("/api/templates/demo/render", files=files, data=data, headers=HEADERS)
    assert response.status_code == status, response.text


def test_timeline_sets_the_length_of_the_reel(client):
    import json
    import subprocess
    timeline = [{"id": "a", "type": "media", "length": 1.0}, {"id": "n1", "type": "media", "length": 0.5}]
    response = client.post(
        "/api/templates/demo/render", headers=HEADERS, data={"timeline": json.dumps(timeline)},
        files={"slot_a": ("a.jpg", _photo()), "slot_n1": ("b.jpg", _photo())},
    )
    assert response.status_code == 200, response.text
    path = main.RENDERS / response.json()["video"].rsplit("/", 1)[1]
    length = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout)
    assert abs(length - 1.5) < 0.1
