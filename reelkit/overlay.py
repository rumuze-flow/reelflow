"""Static overlay: caption bubble, brand mark above the footage, watermark."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def _measure(font_path, text, size):
    font = ImageFont.truetype(font_path, size, layout_engine=ImageFont.Layout.RAQM)
    canvas = Image.new("L", (3000, 600), 0)
    ImageDraw.Draw(canvas).text((1500, 300), text, font=font, fill=255,
                                anchor="mm", direction="rtl", language="ar")
    return canvas.crop(canvas.getbbox()), font


def _fit(font_path, text, max_size, max_width, max_bottom, top):
    """Shrink until the line fits the bubble and the bubble clears the mark."""
    for size in range(max_size, 20, -2):
        strip, _ = _measure(font_path, text, size)
        bottom = top + 84 + strip.height
        if strip.width <= max_width and bottom <= max_bottom:
            return size, strip
    raise SystemExit("caption does not fit the bubble even at 22px; shorten the line")


def build(cfg, text, bubble_y=None, font_size=None, watermark=True, brand_mark=True):
    template = cfg["template"]
    width, height = cfg["video"]["width"], cfg["video"]["height"]
    b = template["bubble"]
    top = b["y"] if bubble_y is None else bubble_y
    max_size = b["font_size"] if font_size is None else font_size
    pad, radius, box_w = b["padding"], b["radius"], b["box_width"]
    mark_cfg = template["brand_mark"]
    font_path = cfg["assets"]["font"]

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    # ---- caption bubble
    if text:
        size, strip = _fit(font_path, text, max_size, box_w - 2 * pad, top + 275, top)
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
        ink = tuple(int(cfg["brand"]["colors"]["bubble_text"].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        tint = Image.new("RGBA", strip.size, ink + (255,))
        tint.putalpha(strip)
        overlay.alpha_composite(tint, ((box[0] + box[2]) // 2 - strip.width // 2, box[1] + 42))

    mark_src = Image.open(cfg["assets"]["mark"]).convert("RGBA")
    alpha_box = mark_src.split()[3].getbbox()

    # ---- R mark above the footage, sized and placed to match the plate sign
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

    # ---- watermark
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
