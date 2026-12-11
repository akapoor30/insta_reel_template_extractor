import subprocess

import pytest
from PIL import Image

from reel_editor import FONTS, EditError, clean_layer, layer_picture, layers_filter


def test_layer_defaults_and_checks():
    layer = clean_layer({"text": "Hi"})
    assert layer["font"] == "classic" and layer["animation"] == "none"
    for bad in (
        {"text": ""},
        {"text": "x", "color": "red"},
        {"text": "x", "size": 5},
        {"text": "x", "animation": "spin"},
        {"text": "x", "kind": "video"},
        {"kind": "image"},
    ):
        with pytest.raises(EditError):
            clean_layer(bad)


def test_text_is_tight_coloured_and_styled(tmp_path):
    plain, red = tmp_path / "a.png", tmp_path / "b.png"
    size_a = layer_picture(clean_layer({"text": "Hello"}), 360, plain)
    layer_picture(clean_layer({"text": "Hello", "font": "impact", "color": "#ff0000", "outline": 0}), 360, red)
    assert "impact" in FONTS
    assert size_a[0] < 360 and size_a[1] < 100  # cut tight, not a full frame
    assert (255, 0, 0, 255) in set(Image.open(red).getdata())
    shadowed, boxed = tmp_path / "c.png", tmp_path / "d.png"
    layer_picture(clean_layer({"text": "Hello", "shadow": 1}), 360, shadowed)
    layer_picture(clean_layer({"text": "Hello", "background": "#0000ff", "bgOpacity": 1}), 360, boxed)
    assert Image.open(boxed).size[0] > Image.open(plain).size[0]
    assert (0, 0, 255, 255) in set(Image.open(boxed).getdata())
    tilted = layer_picture(clean_layer({"text": "Hello", "rotation": 45}), 360, tmp_path / "e.png")
    assert tilted[1] > size_a[1]


def test_long_text_wraps_inside_the_frame(tmp_path):
    width, _ = layer_picture(clean_layer({"text": "word " * 40, "size": 0.08}), 360, tmp_path / "w.png")
    assert width <= 360


def test_sticker_picture_keeps_its_shape(tmp_path):
    source = tmp_path / "s.png"
    Image.new("RGBA", (200, 100), (0, 255, 0, 128)).save(source)
    layer = clean_layer({"kind": "image", "size": 0.5}, source)
    assert layer_picture(layer, 360, tmp_path / "out.png") == (180, 90)


@pytest.mark.parametrize("animation", ["none", "fade", "pop", "slide-up", "slide-left"])
def test_every_animation_renders(tmp_path, animation):
    layer = clean_layer({"text": "Hi", "animation": animation, "x": 0.4, "y": 0.6})
    extra, chain = layers_filter([layer, clean_layer({"text": "B"})], tmp_path, 1, 180, 320)
    out = tmp_path / "o.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=blue:size=180x320:rate=30",
         *extra, "-filter_complex", "[0:v]setsar=1[base];" + chain, "-frames:v", "20",
         "-pix_fmt", "yuv420p", str(out)],
        check=True,
    )
    assert out.stat().st_size > 0
