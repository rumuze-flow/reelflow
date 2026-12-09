"""Static overlay: caption layers, brand mark above the footage, watermark."""
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_WARNED = set()


def font_for(cfg, text):
    """Pick a font that can actually draw this line. Arabic text needs a shaping font;
    Latin text needs a font with Latin glyphs. Wrong font means empty boxes on screen."""
    arabic = bool(ARABIC.search(text))
    if arabic:
        return cfg["assets"]["font"], "rtl", "ar"
    latin = cfg["assets"].get("font_latin")
    if latin:
        return latin, "ltr", "en"
    if "latin" not in _WARNED:
        _WARNED.add("latin")
        print("warning: this brand pack has no assets.font_latin, so Latin captions fall back to "
              "the Arabic font and may render as empty boxes", flush=True)
    return cfg["assets"]["font"], "ltr", "en"


def _measure(font_path, text, size, direction="rtl", language="ar"):
    font = ImageFont.truetype(font_path, size, layout_engine=ImageFont.Layout.RAQM)
    canvas = Image.new("L", (3000, 600), 0)
    ImageDraw.Draw(canvas).text((1500, 300), text, font=font, fill=255,
                                anchor="mm", direction=direction, language=language)
    return canvas.crop(canvas.getbbox()), font


def _fit(font_path, text, max_size, max_width, max_bottom, top, direction="rtl", language="ar"):
    """Shrink until the line fits the bubble and the bubble clears the mark."""
    for size in range(max_size, 20, -2):
        strip, _ = _measure(font_path, text, size, direction, language)
        bottom = top + 84 + strip.height
        if strip.width <= max_width and bottom <= max_bottom:
            return size, strip
    raise SystemExit("caption does not fit the bubble even at 22px; shorten the line")


def _ink(cfg, layer=None, style="bubble"):
    """Bubble text is ink on a white box; plain text sits on the plate itself, so it is light."""
    default = "#FFFFFF" if style == "plain" else cfg["brand"]["colors"].get("bubble_text", "#111426")
    value = (layer or {}).get("color") or default
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def build_caption(cfg, layer):
    """One caption layer as a full-frame RGBA image: bubble (default) or plain text."""
    template = cfg["template"]
    width, height = cfg["video"]["width"], cfg["video"]["height"]
    b = template["bubble"]
    font_path, direction, language = font_for(cfg, layer["text"])
    top = b["y"] if layer.get("y") is None else int(layer["y"])
    max_size = b["font_size"] if layer.get("font_size") is None else int(layer["font_size"])
    style = layer.get("style", "bubble")
    text = layer["text"]

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if style == "plain":
        size, strip = _fit(font_path, text, max_size, width - 2 * 60, top + 275, top,
                           direction, language)
        cast = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        shadow = Image.new("L", (width, height), 0)
        shadow.paste(strip, (width // 2 - strip.width // 2 + 2, top + 3))
        cast.putalpha(shadow.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.85)))
        overlay = Image.alpha_composite(overlay, cast)
        tint = Image.new("RGBA", strip.size, _ink(cfg, layer, "plain") + (255,))
        tint.putalpha(strip)
        overlay.alpha_composite(tint, (width // 2 - strip.width // 2, top))
        return overlay

    pad, radius, box_w = b["padding"], b["radius"], b["box_width"]
    size, strip = _fit(font_path, text, max_size, box_w - 2 * pad, top + 275, top,
                       direction, language)
    box = (width // 2 - box_w // 2, top, width // 2 + box_w // 2, top + 84 + strip.height)
    shape = Image.new("L", (width, height), 0)
    d = ImageDraw.Draw(shape)
    d.rounded_rectangle(box, radius=radius, fill=255)
    tail_x = box[0] + 130
    d.polygon([(tail_x, box[3] - 8), (tail_x + 112, box[3] - 8),
               (tail_x + 22, box[3] + b["tail"])], fill=255)
    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    shadow.putalpha(shape.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.5)))
    overlay = Image.alpha_composite(overlay, shadow)
    fill = Image.new("RGBA", (width, height), (255, 255, 255, 255))
    fill.putalpha(shape)
    overlay = Image.alpha_composite(overlay, fill)
    tint = Image.new("RGBA", strip.size, _ink(cfg, layer, "bubble") + (255,))
    tint.putalpha(strip)
    overlay.alpha_composite(tint, ((box[0] + box[2]) // 2 - strip.width // 2, box[1] + 42))
    return overlay


def build_static(cfg, watermark=True, brand_mark=True):
    """The furniture that is on screen for the whole reel: brand mark and watermark."""
    template = cfg["template"]
    width, height = cfg["video"]["width"], cfg["video"]["height"]
    mark_cfg = template["brand_mark"]
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    mark_src = Image.open(cfg["assets"]["mark"]).convert("RGBA")
    alpha_box = mark_src.split()[3].getbbox()

    if brand_mark and mark_cfg.get("on", True):
        target_h = mark_cfg["height"]
        scale = target_h / (alpha_box[3] - alpha_box[1])
        glyph = mark_src.resize((round(mark_src.width * scale), round(mark_src.height * scale)),
                                Image.LANCZOS)
        box_alpha = glyph.split()[3]
        gb = box_alpha.getbbox()
        x, y = mark_cfg["x"] - gb[0], mark_cfg["y"] - gb[1]
        cast = Image.new("L", (width, height), 0)
        cast.paste(box_alpha, (x + 3, y + 7))
        cast = cast.filter(ImageFilter.GaussianBlur(11)).point(lambda v: int(v * 0.62))
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        layer.putalpha(cast)
        overlay = Image.alpha_composite(overlay, layer)
        overlay.alpha_composite(glyph, (x, y))

    w = template["watermark"]
    if watermark and w.get("on", True):
        stamp = mark_src.resize((w["size"], w["size"]), Image.LANCZOS)
        alpha = stamp.split()[3].point(lambda v: int(v * w["opacity"]))
        stamp.putalpha(alpha)
        cast = Image.new("L", (width, height), 0)
        cast.paste(alpha, (w["x"] + 2, w["y"] + 5))
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        layer.putalpha(cast.filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * 0.85)))
        overlay = Image.alpha_composite(overlay, layer)
        overlay.alpha_composite(stamp, (w["x"], w["y"]))
    return overlay


def build(cfg, text, bubble_y=None, font_size=None, watermark=True, brand_mark=True):
    """Static furniture plus one untimed caption. Kept for callers that want a single image."""
    overlay = build_static(cfg, watermark=watermark, brand_mark=brand_mark)
    if text:
        layer = {"text": text, "style": "bubble", "in": 0.0, "out": None}
        if bubble_y is not None:
            layer["y"] = bubble_y
        if font_size is not None:
            layer["font_size"] = font_size
        overlay = Image.alpha_composite(overlay, build_caption(cfg, layer))
    return overlay


def seat_shadow(cfg):
    """Soft shadow under the footage band, so it sits on the plate."""
    width, height = cfg["video"]["width"], cfg["video"]["height"]
    band = cfg["template"]["band"]
    layer = Image.new("L", (width, height), 0)
    ImageDraw.Draw(layer).rectangle((0, band["y"] - 18, width, band["y"] + band["height"] + 18), fill=255)
    layer = layer.filter(ImageFilter.GaussianBlur(26)).point(lambda v: int(v * 0.45))
    out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    out.putalpha(layer)
    return out
