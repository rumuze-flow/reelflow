#!/usr/bin/env python3
"""reelflow command line.

    reel build --in clip.mp4 --text "..." --out reel.mp4

Everything about the template (plate, mark, font, band, bubble, watermark, encode
settings) lives in a brand pack: config.json plus assets/. The package ships one in
reelflow/defaults, `reel init DIR` copies it somewhere you can edit, and --config
points at a pack of your own.
"""
import argparse
import os
import shutil
import sys

from . import __version__, captions, config, matte, media, overlay, plate, presets, render, sheet
from . import batch as batch_mod

ROOT = config.default_root()


def parse_band(value):
    try:
        y, h = value.split(":")
        return int(y), int(h)
    except ValueError:
        raise SystemExit("--band wants Y:H, e.g. 740:602")


def parse_patch(value):
    parts = value.split(":")
    if len(parts) not in (4, 5):
        raise SystemExit("--patch wants X:Y:W:H or X:Y:W:H:BLUR, e.g. 70:455:115:55:7")
    try:
        numbers = [float(part) for part in parts]
    except ValueError:
        raise SystemExit("--patch wants numbers, got %r" % value)
    rect = {"x": int(numbers[0]), "y": int(numbers[1]),
            "width": int(numbers[2]), "height": int(numbers[3])}
    if len(numbers) == 5:
        rect["blur"] = numbers[4]
    if rect["width"] <= 0 or rect["height"] <= 0:
        raise SystemExit("--patch wants a positive width and height, got %r" % value)
    return rect


def warn_placement(cfg, index, image, template, band_y):
    """A caption that lands on the brand mark or spills into the footage is a look problem,
    not a crash, so it is a warning with the numbers rather than an error."""
    box = image.split()[3].getbbox()
    if not box:
        return
    if box[3] > band_y:
        print("warning: caption %d reaches y=%d, past the footage band at y=%d"
              % (index, box[3], band_y), flush=True)
    mark = template["brand_mark"]
    if not mark.get("on", True):
        return
    from PIL import Image
    mark_src = Image.open(cfg["assets"]["mark"])
    ratio = mark_src.width / float(mark_src.height)
    mark_box = (mark["x"], mark["y"], mark["x"] + int(mark["height"] * ratio), mark["y"] + mark["height"])
    if box[0] < mark_box[2] and box[2] > mark_box[0] and box[1] < mark_box[3] and box[3] > mark_box[1]:
        print("warning: caption %d overlaps the brand mark at %s" % (index, mark_box), flush=True)


def build(args):
    if args.config:
        root = os.path.abspath(args.config)
        root = root if os.path.isdir(root) else os.path.dirname(root)
    else:
        root = ROOT
    cfg = config.load(root)
    template = cfg["template"]
    video = cfg["video"]

    for binary in ("ffmpeg", "ffprobe"):
        media.need(binary)
    if not args.text and not args.captions and not args.no_bubble:
        raise SystemExit("--text or --captions is required (or pass --no-bubble)")

    out_path = os.path.abspath(args.out)
    work = args.work or (out_path + ".work")
    os.makedirs(work, exist_ok=True)

    background = args.background or template["background"]
    cutout = template["cutout"] if args.cutout is None else args.cutout
    if cutout and background == "clip":
        raise SystemExit("--cutout cannot be combined with --background clip "
                         "(the clip is the background in that mode)")

    band_y, band_h = (parse_band(args.band) if args.band
                      else (template["band"]["y"], template["band"]["height"]))
    if band_y + band_h > video["height"]:
        raise SystemExit("band %d+%d is taller than the %dpx frame" % (band_y, band_h, video["height"]))
    template["band"]["y"], template["band"]["height"] = band_y, band_h

    if args.font_size:
        template["bubble"]["font_size"] = args.font_size
    matte_cfg = cfg["matte"]
    args.matte_median = matte_cfg["median_frames"] if args.matte_median is None else args.matte_median
    args.matte_feather = matte_cfg["feather_px"] if args.matte_feather is None else args.matte_feather
    args.matte_top_fade = matte_cfg["top_fade_px"] if args.matte_top_fade is None else args.matte_top_fade
    args.matte_bottom_fade = matte_cfg["bottom_fade_px"] if args.matte_bottom_fade is None else args.matte_bottom_fade
    if args.model is None:
        args.model = matte_cfg["model"]
    if args.cutout_scale is None:
        args.cutout_scale = template.get("cutout_scale", 1.0)
    if args.cutout_anchor is None:
        args.cutout_anchor = template.get("cutout_anchor", "band")
    if args.fps:
        video["fps"] = args.fps
    if args.crf:
        video["crf"] = args.crf
    if args.preset:
        video["preset"] = args.preset

    if getattr(args, "look", None):
        touched = presets.apply(cfg, args.look)
        print("      look '%s' applied (%s)" % (args.look, ", ".join(touched)), flush=True)
        video = cfg["video"]
        template = cfg["template"]
        band_y = template["band"]["y"]
        band_h = template["band"]["height"]
        background = args.background or template.get("background", "plate-blur")
        cutout = template.get("cutout", True) if args.cutout is None else args.cutout

    patches = list(template.get("patch") or ())
    if getattr(args, "patch", None):
        patches += [parse_patch(spec) for spec in args.patch]
    if patches:
        print("      %d patch(es): %s" % (len(patches), ", ".join(
            "%dx%d at %d,%d" % (r["width"], r["height"], r["x"], r["y"]) for r in patches)), flush=True)

    layers = []
    if not args.no_bubble:
        if args.captions:
            layers = captions.load(args.captions)
            if args.text:
                raise SystemExit("pass either --text or --captions, not both")
        else:
            layers = [captions.single(args.text, args.start, args.end)]

    for key in ("music", "voice"):
        path = getattr(args, key, None)
        if path and not os.path.exists(path):
            raise SystemExit("--%s file not found: %s" % (key, path))
    print("[1/5] source", flush=True)
    source = media.resolve_source(args.inp, work)
    info = media.probe(source)
    print("      %dx%d %.1ffps %.2fs audio=%s"
          % (info["width"], info["height"], info["fps"], info["duration"], info["has_audio"]), flush=True)
    slice_start, slice_len = media.window(args.from_s, args.seconds, args.to, info["duration"])
    if slice_start or (slice_len is not None and slice_len < info["duration"] - 0.05):
        print("      using %.2fs from %.2fs of the source" % (slice_len or 0.0, slice_start), flush=True)

    if args.top:
        layers = [captions.top(args.top, slice_len if slice_len is not None else info["duration"])] + layers

    layer_images = []
    if layers:
        captions.fit_to_duration(layers, slice_len if slice_len is not None else info["duration"])
        print("      %d caption layer(s): %s" % (len(layers), ", ".join(
            "%.2f-%.2f" % (layer["in"], layer["out"]) for layer in layers)), flush=True)
        for layer in layers:
            if args.bubble_y is not None:
                layer["y"] = args.bubble_y
            if args.font_size is not None:
                layer["font_size"] = args.font_size
        layer_images = [(layer, overlay.build_caption(cfg, layer)) for layer in layers]
        for index, (layer, image) in enumerate(layer_images, 1):
            warn_placement(cfg, index, image, template, band_y)

    frame_w, frame_h = (video["width"], video["height"]) if background == "clip" \
        else (template["band"]["width"], band_h)
    frames_dir = os.path.join(work, "frames")
    stage = args.stage
    reuse = False
    if stage in ("all", "frames"):
        expected = int(round((slice_len if slice_len is not None else info["duration"]) * video["fps"]))
        existing = sorted(os.path.join(frames_dir, f) for f in os.listdir(frames_dir)
                          if f.endswith(".png")) if os.path.isdir(frames_dir) else []
        reuse = bool(stage == "all" and existing and len(existing) == expected
                     and _frame_size(existing[0]) == (frame_w, frame_h))
        if reuse:
            frames = existing
            print("      reusing %d frames already in %s" % (len(frames), frames_dir), flush=True)
        else:
            if os.path.isdir(frames_dir):
                shutil.rmtree(frames_dir)
            print("[2/5] frames %dx%d" % (frame_w, frame_h), flush=True)
            frames = media.extract_frames(source, frame_w, frame_h, frames_dir,
                                          fps=video["fps"], seconds=slice_len, start=slice_start)
            print("      %d frames" % len(frames), flush=True)
    else:
        if not os.path.isdir(frames_dir):
            raise SystemExit("no frames in %s; run --stage all or --stage frames first" % frames_dir)
        frames = sorted(os.path.join(frames_dir, f) for f in os.listdir(frames_dir)
                        if f.endswith(".png"))
        if not frames:
            raise SystemExit("no frames in %s" % frames_dir)
    if stage == "frames":
        print("stage frames done: %d frames in %s" % (len(frames), frames_dir), flush=True)
        return out_path

    masks = []
    masks_dir = os.path.join(work, "masks")
    if cutout:
        start = max(0, args.matte_start)
        end = len(frames) if args.matte_end is None else min(len(frames), args.matte_end)
        if stage in ("all", "matte"):
            os.makedirs(masks_dir, exist_ok=True)
            wanted = [i for i in range(start, end)
                      if not os.path.exists(os.path.join(masks_dir, "%04d.png" % (i + 1)))]
            if wanted:
                print("[3/5] matte frames %d..%d of %d (%d to do)"
                      % (start, end, len(frames), len(wanted)), flush=True)
                matte.segment([frames[i] for i in wanted], masks_dir, model=args.model,
                              names=[i + 1 for i in wanted])
            else:
                print("[3/5] matte already done for frames %d..%d of %d"
                      % (start, end, len(frames)), flush=True)
            if stage == "matte":
                done = len([f for f in os.listdir(masks_dir) if f.endswith(".png")])
                print("stage matte done: %d/%d masks" % (done, len(frames)), flush=True)
                return out_path
        masks = sorted(os.path.join(masks_dir, f) for f in os.listdir(masks_dir)
                       if f.endswith(".png"))
        if masks and (_frame_size(masks[0]) != (frame_w, frame_h)
                      or _frame_size(masks[-1]) != (frame_w, frame_h)):
            print("      masks are a different size than the frames, re-segmenting", flush=True)
            shutil.rmtree(masks_dir)
            os.makedirs(masks_dir, exist_ok=True)
            matte.segment(frames, masks_dir, model=args.model,
                          names=list(range(1, len(frames) + 1)))
            masks = sorted(os.path.join(masks_dir, f) for f in os.listdir(masks_dir)
                           if f.endswith(".png"))
        if len(masks) != len(frames):
            raise SystemExit("have %d masks for %d frames; finish the matte stage first"
                             % (len(masks), len(frames)))
        missing = [i for i, path in enumerate(masks)
                   if not os.path.exists(os.path.join(masks_dir, "%04d.png" % (i + 1)))]
        if missing:
            print("      %d mask(s) missing, segmenting them now" % len(missing), flush=True)
            matte.segment([frames[i] for i in missing], masks_dir, model=args.model,
                          offset=0, names=[i + 1 for i in missing])
    elif stage == "matte":
        raise SystemExit("cut-out is off; there is nothing to matte")
    else:
        print("[3/5] no cut-out (whole band)", flush=True)

    print("[4/5] composite", flush=True)
    bg = plate.build(cfg, background, frames)
    fs = max(0, args.frame_start)
    fe = len(frames) if args.frame_end is None else min(len(frames), args.frame_end)
    comp_dir = os.path.join(work, "comp")
    final_dir = os.path.join(work, "final")
    if fs == 0 and not reuse:
        for d in (comp_dir, final_dir):
            if os.path.isdir(d):
                shutil.rmtree(d)
    os.makedirs(comp_dir, exist_ok=True)
    os.makedirs(final_dir, exist_ok=True)
    written = []
    if cutout:
        budget = memory_budget()
        per_frame = max(1, frame_h * frame_w * 4 * 4)
        chunk = max(1, budget // per_frame)
        span = fe - fs
        if chunk < span:
            print("      alpha in chunks of %d frames (memory budget %d MB)"
                  % (chunk, budget // (1024 * 1024)), flush=True)
        flicker = []
        pos = fs
        while pos < fe:
            stop = min(fe, pos + chunk)
            done = all(os.path.exists(os.path.join(comp_dir, "%04d.png" % (i + 1)))
                       for i in range(pos, stop))
            if done:
                # the expensive part of a resumed run is the alpha, so a finished chunk is
                # never rebuilt; this is what makes a re-run cost seconds instead of minutes
                print("      frames %d..%d already composited" % (pos, stop), flush=True)
                written += [os.path.join(comp_dir, "%04d.png" % (i + 1)) for i in range(pos, stop)]
                pos = stop
                continue
            stack = matte.clean(masks[pos:stop], (frame_h, frame_w),
                                largest_region=args.matte_largest_region,
                                fill_holes=args.matte_fill_holes)
            part, stats = matte.stabilise(stack,
                                          median_frames=args.matte_median,
                                          feather_px=args.matte_feather,
                                          top_fade=args.matte_top_fade,
                                          bottom_fade=args.matte_bottom_fade)
            flicker.append(stats["flicker_mean"])
            written += render.composite(frames[pos:stop], bg, cfg, comp_dir, alpha=part,
                                        scale=args.cutout_scale, anchor=args.cutout_anchor,
                                        background=background, offset=pos, patches=patches)
            del stack, part
            pos = stop
        if flicker:
            print("      flicker mean %.4f" % (sum(flicker) / len(flicker)), flush=True)
    else:
        written = render.composite(frames[fs:fe], bg, cfg, comp_dir, alpha=None,
                                   scale=args.cutout_scale, anchor=args.cutout_anchor,
                                   background=background, offset=fs, patches=patches)

    comp_paths = [os.path.join(comp_dir, "%04d.png" % (i + 1)) for i in range(fs, fe)]
    missing = [p for p in comp_paths if not os.path.exists(p)]
    if missing:
        raise SystemExit("%d frame(s) in %d..%d are not composited (first missing: %s); run the "
                         "same range again to finish them" % (len(missing), fs, fe, missing[0]))

    static = overlay.build_static(cfg, watermark=args.watermark, brand_mark=args.brand_mark)
    static.save(os.path.join(work, "overlay.png"))
    for index, (layer, image) in enumerate(layer_images, 1):
        image.save(os.path.join(work, "caption_%02d.png" % index))
    todo = [p for p in comp_paths
            if not os.path.exists(os.path.join(final_dir, os.path.basename(p)))]
    if len(todo) < len(comp_paths):
        print("      %d of %d frames already overlaid" % (len(comp_paths) - len(todo), len(comp_paths)),
              flush=True)
    render.overlay_frames(todo, static, layer_images, video["fps"], final_dir, offset=fs)
    if args.no_encode:
        print("composite done for frames %d..%d (%d written)" % (fs, fe, len(comp_paths)), flush=True)
        return out_path

    print("[5/5] encode", flush=True)
    reel_seconds = len(comp_paths) / float(video["fps"])
    if args.music:
        print("      music %s%s" % (os.path.basename(args.music),
                                    " under %s" % os.path.basename(args.voice) if args.voice else
                                    " under the clip's audio" if info["has_audio"] else ""),
              flush=True)
    render.encode(final_dir, source, out_path, cfg, has_audio=info["has_audio"],
                  music=args.music, voice=args.voice, duration=reel_seconds,
                  music_gain_db=args.music_gain)
    if args.contact_sheet:
        target = args.contact_sheet if args.contact_sheet != "auto" else out_path + ".sheet.png"
        print("      contact sheet %s" % sheet.write(out_path, target), flush=True)
    size_mb = os.path.getsize(out_path) / 1e6
    if not getattr(args, "quiet_final", False):
        print("done: %s (%.2f MB, %d frames)" % (out_path, size_mb, len(comp_paths)), flush=True)
    return out_path


# every option `reel build` reads, so a batch row can override any of them
BUILD_DEFAULTS = {
    "inp": None, "text": "", "top": "", "look": None, "contact_sheet": "auto", "patch": None,
    "music": None, "voice": None, "music_gain": None,
    "captions": None, "start": None, "end": None, "out": None,
    "cutout": None, "background": None, "band": None, "bubble_y": None, "font_size": None,
    "watermark": True, "brand_mark": True, "no_bubble": False,
    "cutout_scale": None, "cutout_anchor": None, "model": None,
    "matte_median": None, "matte_feather": None, "matte_top_fade": None, "matte_bottom_fade": None,
    "matte_largest_region": True, "matte_fill_holes": True,
    "from_s": 0.0, "to": None, "seconds": None, "fps": None, "crf": None, "preset": None,
    "work": None, "config": None, "stage": "all", "matte_start": 0, "matte_end": None,
    "frame_start": 0, "frame_end": None, "no_encode": False, "quiet_final": False,
}


def _frame_size(path):
    from PIL import Image
    with Image.open(path) as image:
        return image.size


def memory_budget():
    """How much RAM the alpha pass may use. REELFLOW_MEMORY_BUDGET_MB overrides it."""
    raw = os.environ.get("REELFLOW_MEMORY_BUDGET_MB")
    if raw:
        try:
            return max(64, int(float(raw))) * 1024 * 1024
        except ValueError:
            raise SystemExit("REELFLOW_MEMORY_BUDGET_MB must be a number of megabytes, got %r" % raw)
    return 384 * 1024 * 1024


def captions_cmd(args):
    """Turn a word-level transcript from any ASR into a captions document reelflow can use."""
    import json
    if not os.path.exists(args.from_json):
        raise SystemExit("transcript not found: %s" % args.from_json)
    try:
        with open(args.from_json, encoding="utf-8") as fh:
            payload = json.load(fh)
    except json.JSONDecodeError as err:
        raise SystemExit("%s is not valid JSON: %s" % (args.from_json, err))
    words = captions.from_asr(payload)
    document = {"words": words, "chunk": args.chunk, "style": args.style}
    layers = captions.load(document)  # validate what we are about to write
    text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote %s: %d words in %d caption layer(s)" % (args.out, len(words), len(layers)),
              flush=True)
    else:
        sys.stdout.write(text)
    return args.out


def batch(args):
    jobs = batch_mod.load(args.plan, out_dir=args.out_dir)
    out_dir = os.path.abspath(args.out_dir or os.path.dirname(os.path.abspath(args.plan)))
    defaults = dict(BUILD_DEFAULTS)
    defaults["config"] = args.config
    for key in ("crf", "preset", "fps"):
        if getattr(args, key) is not None:
            defaults[key] = getattr(args, key)
    print("[batch] %d row(s) in %s" % (len(jobs), args.plan), flush=True)
    return batch_mod.run(jobs, build, defaults, out_dir, plan_path=args.plan)


def init(args):
    target = os.path.abspath(args.directory)
    os.makedirs(target, exist_ok=True)
    if os.path.exists(os.path.join(target, "config.json")) and not args.force:
        raise SystemExit("%s already holds a config.json; pass --force to overwrite it" % target)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(target, "assets"), dirs_exist_ok=True)
    shutil.copy2(os.path.join(ROOT, "config.json"), os.path.join(target, "config.json"))
    print("wrote %s/config.json and %s/assets" % (target, target))
    print("edit them, then pass --config %s to reel build" % target)
    return target


def make_parser():
    parser = argparse.ArgumentParser(prog="reel", description="reelflow - branded vertical reel builder")
    parser.add_argument("--version", action="version", version="reelflow " + __version__)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="build one reel")
    b.add_argument("--in", dest="inp", required=True, help="local video file or public share URL")
    b.add_argument("--text", default="", help="one caption line inside the bubble")
    b.add_argument("--top", default="", help="a second line that stays at the top for the whole reel")
    b.add_argument("--music", help="music bed file: looped or trimmed to the reel, ducked under the voice")
    b.add_argument("--voice", help="voice track to use instead of the clip's own audio (a phone note, a TTS file)")
    b.add_argument("--music-gain", type=float, metavar="DB", help="music level under the voice, in dB")
    b.add_argument("--patch", action="append", metavar="X:Y:W:H[:BLUR]",
                   help="blur a box out of the footage, repeatable (a channel bug burned into the clip)")
    b.add_argument("--look", help="named look from reelflow/defaults/presets (meme, ...)")
    b.add_argument("--contact-sheet", nargs="?", const="auto", default="auto",
                   help="write a contact sheet of frames (default <out>.sheet.png)")
    b.add_argument("--no-contact-sheet", dest="contact_sheet", action="store_const", const=None,
                   help="skip the contact sheet")
    b.add_argument("--captions", help="JSON file of timed caption layers (more than one line)")
    b.add_argument("--start", type=float, help="when the --text line appears, in seconds")
    b.add_argument("--end", type=float, help="when the --text line disappears, in seconds")
    b.add_argument("--out", required=True, help="output mp4 path")
    b.add_argument("--cutout", dest="cutout", action="store_true", default=None,
                   help="segment the subject and drop the clip's background")
    b.add_argument("--no-cutout", dest="cutout", action="store_false",
                   help="keep the whole footage band instead of cutting the subject out")
    b.add_argument("--background", choices=["plate-blur", "plate", "clip"],
                   help="plate-blur (default) | plate | clip (clip fills the frame)")
    b.add_argument("--band", help="footage band as Y:H, default from config")
    b.add_argument("--bubble-y", type=int, help="bubble top edge in px")
    b.add_argument("--font-size", type=int, help="max caption font size in px")
    b.add_argument("--watermark", dest="watermark", action="store_true", default=True,
                   help="draw the watermark (default on)")
    b.add_argument("--no-watermark", dest="watermark", action="store_false")
    b.add_argument("--brand-mark", dest="brand_mark", action="store_true", default=True,
                   help="draw the brand mark above the footage (default on)")
    b.add_argument("--no-brand-mark", dest="brand_mark", action="store_false")
    b.add_argument("--no-bubble", action="store_true", help="skip the caption bubble")
    b.add_argument("--cutout-scale", type=float, default=None,
                   help="scale the cut-out subject (1.0 = band size, 1.7 = fills the frame)")
    b.add_argument("--cutout-anchor", choices=["band", "frame"], default=None,
                   help="align the subject's feet to the band bottom or the frame bottom")
    b.add_argument("--model", default=None, help="rembg model for --cutout (default from config)")
    b.add_argument("--matte-median", type=int, default=None, help="temporal median window in frames")
    b.add_argument("--matte-feather", type=float, default=None, help="edge feather in px")
    b.add_argument("--matte-top-fade", type=int, default=None, help="fade px at the top of the frame")
    b.add_argument("--matte-bottom-fade", type=int, default=None, help="fade px at the bottom of the frame")
    b.add_argument("--no-matte-largest-region", dest="matte_largest_region", action="store_false", default=True)
    b.add_argument("--no-matte-fill-holes", dest="matte_fill_holes", action="store_false", default=True)
    b.add_argument("--from", dest="from_s", type=float, default=0.0,
                   help="start of the slice taken from the source, in seconds")
    b.add_argument("--to", type=float, help="end of the slice, as a time in the source")
    b.add_argument("--seconds", type=float, help="length of the slice, from --from")
    b.add_argument("--fps", type=int, help="override output fps")
    b.add_argument("--crf", type=int, help="override x264 crf")
    b.add_argument("--preset", help="override x264 preset")
    b.add_argument("--work", help="working directory (default: <out>.work)")
    b.add_argument("--config", help="directory holding config.json and assets/ (default: the packaged brand pack)")
    b.add_argument("--stage", choices=["all", "frames", "matte", "rest"], default="all",
                   help="run one stage and stop (resumable builds)")
    b.add_argument("--matte-start", type=int, default=0, help="first frame index for --stage matte")
    b.add_argument("--matte-end", type=int, default=None, help="last frame index for --stage matte")
    b.add_argument("--frame-start", type=int, default=0, help="first frame to composite")
    b.add_argument("--frame-end", type=int, default=None, help="last frame to composite")
    b.add_argument("--no-encode", action="store_true", help="stop after compositing")
    ca = sub.add_parser("captions", help="turn a word-level transcript into a captions document")
    ca.add_argument("--from-json", required=True,
                    help="transcript with word timings (whisper-style segments, or {word,start,end} list)")
    ca.add_argument("--chunk", type=int, default=3, help="words shown at once (default 3)")
    ca.add_argument("--style", default="rolling", help="caption style for the generated layers")
    ca.add_argument("--out", help="where to write the captions document (default: stdout)")
    ba = sub.add_parser("batch", help="build one reel per row of a plan file")
    ba.add_argument("--plan", required=True, help="JSON plan with a jobs list")
    ba.add_argument("--out-dir", help="where relative out paths land (default: next to the plan)")
    ba.add_argument("--config", help="brand pack directory for every row")
    ba.add_argument("--crf", type=int, help="override x264 crf for every row")
    ba.add_argument("--preset", help="override x264 preset for every row")
    ba.add_argument("--fps", type=int, help="override output fps for every row")
    i = sub.add_parser("init", help="copy the packaged brand pack to a directory you can edit")
    i.add_argument("directory", help="where to write config.json and assets/")
    i.add_argument("--force", action="store_true", help="overwrite an existing config.json")
    return parser


def main(argv=None):
    args = make_parser().parse_args(argv)
    if args.command == "build":
        build(args)
    elif args.command == "batch":
        batch(args)
    elif args.command == "captions":
        captions_cmd(args)
    elif args.command == "init":
        init(args)


if __name__ == "__main__":
    main()
