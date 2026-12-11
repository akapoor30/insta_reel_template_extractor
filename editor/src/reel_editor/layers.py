"""Text, emoji and picture stickers laid over a slot.

Each layer is drawn to its own transparent picture, cut tight around the artwork, and
laid over the slot's video by ffmpeg, so animations are done by moving or fading it.
"""

import re
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont

from .clip import EditError

_SUPPLEMENTAL = Path("/System/Library/Fonts/Supplemental")
# id -> (label, CSS font family for the preview, font file or None for the built-in font)
FONTS: dict[str, tuple[str, str, Path | None]] = {
    "classic": ("Classic", "sans-serif", None),
    "impact": ("Impact", "Impact, sans-serif", _SUPPLEMENTAL / "Impact.ttf"),
    "arial-black": ("Arial Black", "'Arial Black', sans-serif", _SUPPLEMENTAL / "Arial Black.ttf"),
    "trebuchet": ("Trebuchet", "'Trebuchet MS', sans-serif", _SUPPLEMENTAL / "Trebuchet MS Bold.ttf"),
    "georgia": ("Georgia", "Georgia, serif", _SUPPLEMENTAL / "Georgia Bold.ttf"),
    "didot": ("Didot", "Didot, serif", _SUPPLEMENTAL / "Didot.ttc"),
    "typewriter": ("Typewriter", "'American Typewriter', serif", _SUPPLEMENTAL / "AmericanTypewriter.ttc"),
    "courier": ("Courier", "'Courier New', monospace", _SUPPLEMENTAL / "Courier New Bold.ttf"),
    "script": ("Script", "'Snell Roundhand', cursive", _SUPPLEMENTAL / "SnellRoundhand.ttc"),
    "brush": ("Brush", "'Brush Script MT', cursive", _SUPPLEMENTAL / "Brush Script.ttf"),
    "chalk": ("Chalk", "Chalkduster, fantasy", _SUPPLEMENTAL / "Chalkduster.ttf"),
    "comic": ("Comic", "'Comic Sans MS', cursive", _SUPPLEMENTAL / "Comic Sans MS Bold.ttf"),
}
EMOJI_FONT = Path("/System/Library/Fonts/Apple Color Emoji.ttc")
ANIMATIONS = ("none", "fade", "pop", "slide-up", "slide-left")
KINDS = ("text", "emoji", "image")
ANIMATION_SECONDS = 0.4

DEFAULT_LAYER = {
    "kind": "text", "text": "", "font": "classic", "color": "#ffffff",
    "size": 0.07, "x": 0.5, "y": 0.15, "rotation": 0.0,
    "outline": 0.5, "outlineColor": "#000000", "shadow": 0.0,
    "background": None, "bgOpacity": 0.6, "animation": "none",
}
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


def clean_layer(layer: dict, sticker: Path | None = None) -> dict:
    """Check one layer and fill in the defaults. `sticker` is the picture file of an image layer."""
    if not isinstance(layer, dict):
        raise EditError("A text or sticker layer is malformed.")
    layer = {**DEFAULT_LAYER, **layer}
    out = {"kind": layer["kind"], "animation": layer["animation"]}
    if out["kind"] not in KINDS:
        raise EditError("Unknown layer type.")
    if out["animation"] not in ANIMATIONS:
        raise EditError("Unknown animation.")
    try:
        for name in ("size", "x", "y", "rotation", "outline", "shadow", "bgOpacity"):
            out[name] = float(layer[name])
    except (TypeError, ValueError) as error:
        raise EditError("A layer has a value that is not a number.") from error
    if not 0.02 <= out["size"] <= 1.0:
        raise EditError("Size is out of range.")
    if not (-0.5 <= out["x"] <= 1.5 and -0.5 <= out["y"] <= 1.5):
        raise EditError("Position is out of range.")
    if not -360 <= out["rotation"] <= 360:
        raise EditError("Rotation is out of range.")
    if not (0 <= out["outline"] <= 1 and 0 <= out["shadow"] <= 1 and 0 <= out["bgOpacity"] <= 1):
        raise EditError("Outline, shadow and background strength are between 0 and 1.")
    out["font"] = layer["font"] if layer["font"] in FONTS else "classic"
    for name in ("color", "outlineColor"):
        if not isinstance(layer[name], str) or not _HEX.fullmatch(layer[name]):
            raise EditError("Colours look like #ff8800.")
        out[name] = layer[name]
    background = layer["background"]
    if background is not None and (not isinstance(background, str) or not _HEX.fullmatch(background)):
        raise EditError("Colours look like #ff8800.")
    out["background"] = background
    text = layer["text"]
    if not isinstance(text, str) or len(text) > 200:
        raise EditError("Text can be up to 200 characters.")
    out["text"] = text.strip()
    if out["kind"] in ("text", "emoji") and not out["text"]:
        raise EditError("A text or emoji layer needs some text.")
    if out["kind"] == "image":
        if sticker is None or not Path(sticker).is_file():
            raise EditError("A sticker layer is missing its picture.")
        out["path"] = str(sticker)
    return out


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    """The chosen font; the built-in one if the file is not on this computer."""
    file = FONTS.get(name, FONTS["classic"])[2]
    if file is not None and file.is_file():
        try:
            return ImageFont.truetype(str(file), size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def _wrap(text: str, font: ImageFont.FreeTypeFont, limit: float) -> str:
    """Break lines at spaces so none is wider than `limit`; keeps the user's own line breaks."""
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            trial = f"{line} {word}".strip()
            if line and font.getlength(trial) > limit:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return "\n".join(lines)


def _text_picture(layer: dict, width: int) -> Image.Image:
    size = max(8, round(layer["size"] * width))
    font = _font(layer["font"], size)
    stroke = round(layer["outline"] * size * 0.15)
    pad = round(size * 0.25) if layer["background"] else 0
    margin = round(size * 0.3) + stroke  # room for the shadow
    text = _wrap(layer["text"], font, width * 0.9 - 2 * (stroke + pad))
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    left, top, right, bottom = probe.multiline_textbbox(
        (0, 0), text, font=font, stroke_width=stroke, align="center", anchor="ma"
    )
    box_w, box_h = int(right - left) + 2 * pad, int(bottom - top) + 2 * pad
    canvas = Image.new("RGBA", (box_w + 2 * margin, box_h + 2 * margin))
    origin = (margin + pad - left, margin + pad - top)  # puts the text's box at (margin + pad, ...)

    if layer["background"]:
        red, green, blue = ImageColor.getrgb(layer["background"])
        ImageDraw.Draw(canvas).rounded_rectangle(
            (margin, margin, margin + box_w, margin + box_h), radius=size * 0.25,
            fill=(red, green, blue, round(255 * layer["bgOpacity"])),
        )
    if layer["shadow"]:
        shade = Image.new("RGBA", canvas.size)
        ImageDraw.Draw(shade).multiline_text(
            (origin[0], origin[1] + size * 0.06 * layer["shadow"] * 2), text, font=font, fill=(0, 0, 0, 200),
            stroke_width=stroke, stroke_fill=(0, 0, 0, 200), align="center", anchor="ma",
        )
        canvas = Image.alpha_composite(canvas, shade.filter(ImageFilter.GaussianBlur(size * 0.05 * layer["shadow"])))
    ImageDraw.Draw(canvas).multiline_text(
        origin, text, font=font, fill=layer["color"], stroke_width=stroke,
        stroke_fill=layer["outlineColor"], align="center", anchor="ma",
    )
    return canvas


def _emoji_picture(layer: dict, width: int) -> Image.Image:
    if not EMOJI_FONT.is_file():
        raise EditError("Emoji stickers need macOS.")
    face = ImageFont.truetype(str(EMOJI_FONT), 160)  # the only size this font comes in
    canvas = Image.new("RGBA", (int(face.getlength(layer["text"])) + 40, 220))
    ImageDraw.Draw(canvas).text((20, 10), layer["text"], font=face, embedded_color=True)
    canvas = canvas.crop(canvas.getbbox() or (0, 0, 1, 1))
    target = max(8, round(layer["size"] * width))
    return canvas.resize((target, max(1, round(canvas.height * target / canvas.width))), Image.LANCZOS)


def _sticker_picture(layer: dict, width: int) -> Image.Image:
    try:
        with Image.open(layer["path"]) as sticker:
            picture = sticker.convert("RGBA")
    except OSError as error:
        raise EditError("A sticker picture could not be read.") from error
    target = max(8, round(layer["size"] * width))
    return picture.resize((target, max(1, round(picture.height * target / picture.width))), Image.LANCZOS)


def layer_picture(layer: dict, width: int, target: Path) -> tuple[int, int]:
    """Draw a layer, tilted, as a tight transparent PNG. Returns its size."""
    make = {"text": _text_picture, "emoji": _emoji_picture, "image": _sticker_picture}[layer["kind"]]
    picture = make(layer, width)
    if layer["rotation"]:
        picture = picture.rotate(-layer["rotation"], expand=True, resample=Image.BICUBIC)
    picture.save(target)
    return picture.size


def layers_filter(layers: list[dict], folder: Path, number: int, width: int, height: int) -> tuple[list[str], str]:
    """ffmpeg inputs (starting at input 1) and the filter chain that lays the layers over `[base]`.

    The last step has no output label, so ffmpeg takes it as the result.
    """
    inputs: list[str] = []
    chain: list[str] = []
    last = "base"
    for index, layer in enumerate(layers):
        png = folder / f"layer_{number:03}_{index}.png"
        layer_picture(layer, width, png)
        inputs += ["-loop", "1", "-i", str(png)]
        k, d = index + 1, ANIMATION_SECONDS
        pre = f"[{k}:v]format=rgba"
        cx, cy = layer["x"] * width, layer["y"] * height
        x, y = f"{cx:.2f}-w/2", f"{cy:.2f}-h/2"
        match layer["animation"]:
            case "fade":
                pre += f",fade=t=in:st=0:d={d}:alpha=1"
            case "pop":
                grow = f"min(1,t/{d})"
                pre += (
                    f",fade=t=in:st=0:d=0.15:alpha=1,scale=w='max(2,trunc(iw*{grow}/2)*2)'"
                    f":h='max(2,trunc(ih*{grow}/2)*2)':eval=frame"
                )
            case "slide-up":
                pre += f",fade=t=in:st=0:d={d}:alpha=1"
                y += f"+(1-min(1,t/{d}))*{0.08 * height:.2f}"
            case "slide-left":
                pre += f",fade=t=in:st=0:d={d}:alpha=1"
                x += f"+(1-min(1,t/{d}))*{0.1 * width:.2f}"
        chain.append(f"{pre}[L{k}]")
        chain.append(f"[{last}][L{k}]overlay=x='{x}':y='{y}':format=auto[o{k}]")
        last = f"o{k}"
    chain[-1] = chain[-1].removesuffix(f"[{last}]")
    return inputs, ";".join(chain)
