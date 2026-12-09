"""Contact sheet: a grid of frames from a finished reel, so a reviewer sees the whole thing at once."""
import os
import subprocess

from PIL import Image

from . import media


def write(reel_path, out_path, cols=5, rows=2, tile_width=360):
    """Grab evenly spaced frames and tile them. Returns the path written."""
    info = media.probe(reel_path)
    duration = info["duration"] or 0.0
    if duration <= 0:
        raise SystemExit("cannot read a duration from %s; no contact sheet written" % reel_path)
    count = cols * rows
    tmp_dir = out_path + ".frames"
    os.makedirs(tmp_dir, exist_ok=True)
    tiles = []
    for index in range(count):
        moment = duration * (index + 0.5) / count
        frame = os.path.join(tmp_dir, "%02d.png" % index)
        media.need("ffmpeg")
        media.run(["ffmpeg", "-y", "-v", "error", "-ss", "%.3f" % moment, "-i", reel_path,
                   "-frames:v", "1", frame], "contact sheet frame")
        tiles.append(Image.open(frame).convert("RGB"))
    tile_h = max(1, round(tiles[0].height * tile_width / tiles[0].width))
    sheet = Image.new("RGB", (cols * tile_width, rows * tile_h), (12, 12, 12))
    for index, tile in enumerate(tiles):
        sheet.paste(tile.resize((tile_width, tile_h), Image.LANCZOS),
                    ((index % cols) * tile_width, (index // cols) * tile_h))
    sheet.save(out_path)
    for name in os.listdir(tmp_dir):
        os.remove(os.path.join(tmp_dir, name))
    os.rmdir(tmp_dir)
    return out_path
