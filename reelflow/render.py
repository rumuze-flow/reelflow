"""Composite frames onto the background and encode the reel."""
import os

import cv2
import numpy as np
from PIL import Image, ImageFilter

from . import media


def _frame_paths(frames):
    return frames


def apply_patches(image, patches):
    """Blur small boxes out of the footage. A channel bug burned into a clip sits at fixed
    pixels, so covering it here removes it from the cut-out instead of leaving a smudge on
    the finished frame."""
    for rect in patches or ():
        x, y = int(rect["x"]), int(rect["y"])
        w, h = int(rect["width"]), int(rect["height"])
        radius = float(rect.get("blur", 8))
        box = (x, y, x + w, y + h)
        patch = image.crop(box)
        median = int(rect.get("median", 0))
        if median >= 3:
            # a burned-in logo is thin bright strokes; a median takes the tone around them
            # away with them, where a blur would only spread the strokes into a bright blob
            patch = patch.filter(ImageFilter.MedianFilter(median if median % 2 else median + 1))
        blurred = patch.filter(ImageFilter.GaussianBlur(radius))
        # blend through a soft-edged mask, or the patch reads as a smudge with a hard seam
        mask = Image.new("L", (w, h), 0)
        inset = max(1, min(w, h) // 6)
        mask.paste(255, (inset, inset, w - inset, h - inset))
        mask = mask.filter(ImageFilter.GaussianBlur(max(1.0, inset)))
        image.paste(Image.composite(blurred, image.crop(box), mask), (x, y))
    return image


def composite(frames, plate, cfg, outdir, alpha=None, scale=1.0, anchor="band",
              background="plate-blur", offset=0, patches=None):
    """Write one finished 1080x1920 frame per input frame. Returns the output paths."""
    os.makedirs(outdir, exist_ok=True)
    video = cfg["video"]
    width, height = video["width"], video["height"]
    band = cfg["template"]["band"]
    by, bh = band["y"], band["height"]
    written = []

    if background == "clip":
        for i, frame in enumerate(frames, 1):
            out = os.path.join(outdir, "%04d.png" % (offset + i))
            apply_patches(Image.open(frame).convert("RGB"), patches).save(out)
            written.append(out)
        return written

    from .overlay import seat_shadow
    seat = seat_shadow(cfg) if background.startswith("plate") else None

    if alpha is None:
        # whole band of footage, hard edge with a soft seat shadow (the v16 look)
        for i, frame in enumerate(frames, 1):
            canvas = plate.copy().convert("RGBA")
            if seat is not None:
                canvas = Image.alpha_composite(canvas, seat)
            band_img = apply_patches(Image.open(frame).convert("RGB"),
                                     patches).resize((width, bh), Image.LANCZOS)
            canvas.paste(band_img, (0, by))
            out = os.path.join(outdir, "%04d.png" % (offset + i))
            canvas.convert("RGB").save(out)
            written.append(out)
        return written

    # cut-out: scaled subject over the plate, soft shadow underneath
    scaled_h = int(round(bh * scale))
    scaled_w = int(round(width * scale))
    x0 = (width - scaled_w) // 2
    y0 = (by + bh - scaled_h) if anchor == "band" else (height - scaled_h)
    window = np.ones((scaled_h, 1), np.float32)
    edge = min(40, scaled_h // 4)
    window[:edge, 0] = np.linspace(0, 1, edge)
    window[-edge:, 0] = np.linspace(1, 0, edge)

    for i, frame in enumerate(frames, 1):
        a = alpha[i - 1]
        fg = apply_patches(Image.open(frame).convert("RGB"),
                           patches).resize((scaled_w, scaled_h), Image.LANCZOS)
        am = cv2.resize(a, (scaled_w, scaled_h), interpolation=cv2.INTER_LINEAR) * window
        shadow = cv2.GaussianBlur(am, (0, 0), 24) * 0.20
        shift = np.pad(shadow, ((8, 0), (0, 0)))[:scaled_h]
        canvas = np.array(plate.convert("RGB")).astype(np.float32)
        sy0, sy1 = max(0, y0), min(height, y0 + scaled_h)
        sx0, sx1 = max(0, x0), min(width, x0 + scaled_w)
        canvas[sy0:sy1, sx0:sx1] *= (1 - shift[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0])[..., None]
        patch = np.array(fg).astype(np.float32)
        region = canvas[sy0:sy1, sx0:sx1]
        am_cut = am[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0][..., None]
        canvas[sy0:sy1, sx0:sx1] = patch[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] * am_cut + region * (1 - am_cut)
        out = os.path.join(outdir, "%04d.png" % (offset + i))
        Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8)).save(out)
        written.append(out)
    return written


def overlay_frames(paths, static, layer_images, fps, outdir, offset=0):
    """Composite the static furniture plus every caption layer active at that frame's time.

    Layers draw in z order (lowest first), and layers with the same z keep the order they were
    given in, so an overlap is decided by `z` rather than by where a line sits in the file."""
    layer_images = sorted(layer_images, key=lambda pair: pair[0].get("z", 0))
    os.makedirs(outdir, exist_ok=True)
    written = []
    for i, path in enumerate(paths, 1):
        # a resumed run hands over a subset of frames, so take the time from the frame
        # number in the filename and a caption cannot drift onto the wrong frame
        stem = os.path.splitext(os.path.basename(path))[0]
        index = int(stem) if stem.isdigit() else offset + i
        t = (index - 1) / float(fps)
        canvas = Image.open(path).convert("RGBA")
        canvas = Image.alpha_composite(canvas, static)
        for layer, image in layer_images:
            if layer["in"] <= t and (layer["out"] is None or t < layer["out"]):
                canvas = Image.alpha_composite(canvas, image)
        out = os.path.join(outdir, "%04d.png" % index)
        canvas.convert("RGB").save(out)
        written.append(out)
    return written


def encode(frame_dir, source, out_path, cfg, has_audio=True, music=None, voice=None,
           duration=None, music_gain_db=None):
    media.need("ffmpeg")
    video = cfg["video"]
    first = os.path.join(frame_dir, "%04d.png" % 1)
    if not os.path.exists(first):
        raise SystemExit("nothing to encode: %s is missing (did the composite finish?)" % first)
    got = Image.open(first).size
    want = (video["width"], video["height"])
    if got != want:
        raise SystemExit("frames in %s are %dx%d but the pack encodes %dx%d; that work dir was "
                         "built for a different frame size, so point --work somewhere else or "
                         "clear it and re-run" % (frame_dir, got[0], got[1], want[0], want[1]))
    from . import audio
    voice_src = voice or source
    voice_ok = bool(voice) or has_audio
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-framerate", str(video["fps"]),
           "-i", os.path.join(frame_dir, "%04d.png")]
    voice_index = music_index = None
    next_index = 1
    if voice_ok:
        cmd += ["-i", voice_src]
        voice_index, next_index = next_index, next_index + 1
    if music:
        # a bed shorter than the reel repeats; -shortest ends it with the picture
        cmd += ["-stream_loop", "-1", "-i", music]
        music_index, next_index = next_index, next_index + 1
    cmd += ["-map", "0:v:0"]
    opts = audio.settings(cfg, music_gain_db=music_gain_db)
    if music:
        if voice_index is not None:
            graph, label = audio.mix_graph(voice_index, music_index, duration, opts)
        else:
            graph, label = audio.music_only_graph(music_index, duration, opts)
        cmd += ["-filter_complex", graph, "-map", label]
    elif voice_ok:
        cmd += ["-map", "%d:a:0" % voice_index]
    cmd += ["-c:v", video["codec"], "-crf", str(video["crf"]), "-preset", video["preset"],
            "-pix_fmt", video["pix_fmt"], "-movflags", video["movflags"],
            "-r", str(video["fps"])]
    if music:
        cmd += ["-c:a", "aac", "-b:a", opts["bitrate"]]
    elif voice_ok:
        cmd += ["-c:a", "aac", "-b:a", "160k"]
    cmd += ["-shortest", out_path]
    media.run(cmd, "encode")
    return out_path
