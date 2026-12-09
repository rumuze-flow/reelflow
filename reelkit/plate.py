"""Background treatments. The approved plate asset is never modified on disk."""
import os
from PIL import Image, ImageDraw, ImageFilter


def build(cfg, mode, frames=None):
    """mode: plate | plate-blur | clip"""
    video = cfg["video"]
    width, height = video["width"], video["height"]
    if mode == "clip":
        if not frames:
            raise SystemExit("background 'clip' needs frames")
        return None  # handled per frame in render
    plate = Image.open(cfg["assets"]["plate"]).convert("RGB")
    if plate.size != (width, height):
        raise SystemExit("plate is %s, template wants %sx%s" % (plate.size, width, height))
    if mode == "plate":
        return plate
    if mode != "plate-blur":
        raise SystemExit("unknown background '%s' (use plate, plate-blur or clip)" % mode)
    # blur the wall, keep the sign area readable, feathered window over the sign
    blurred = plate.filter(ImageFilter.GaussianBlur(16))
    box = (300, 470, 620, 790)
    sign = plate.crop(box).filter(ImageFilter.GaussianBlur(4))
    layered = blurred.copy()
    layered.paste(sign, (box[0], box[1]))
    window = Image.new("L", (width, height), 0)
    ImageDraw.Draw(window).ellipse((330, 500, 600, 770), fill=255)
    window = window.filter(ImageFilter.GaussianBlur(70))
    return Image.composite(layered, blurred, window)
