"""Batch builds: one plan file in, one reel per row out.

A page that posts daily does not want to type a command per reel. A plan is a JSON file
of rows, each row the same options `reel build` takes:

    {"jobs": [
      {"in": "monday.mp4", "text": "first line", "out": "monday.mp4"},
      {"in": "tuesday.mp4", "captions": "tuesday.json", "out": "tuesday.mp4", "from": 5, "to": 9}
    ]}

The whole plan is checked before anything renders, so a bad row is named with its number
and its reason while the output directory is still empty. If a build fails partway, the
run stops on that row: the reel being written stays as `<out>.part` and is never renamed,
so a half-finished set cannot look complete.
"""
import json
import os
import shutil

# every key a row may carry, mapped to the build option it feeds
ROW_KEYS = {
    "in": "inp",
    "out": "out",
    "text": "text",
    "captions": "captions",
    "start": "start",
    "end": "end",
    "from": "from_s",
    "to": "to",
    "seconds": "seconds",
    "cutout": "cutout",
    "background": "background",
    "band": "band",
    "bubble_y": "bubble_y",
    "font_size": "font_size",
    "watermark": "watermark",
    "brand_mark": "brand_mark",
    "no_bubble": "no_bubble",
    "cutout_scale": "cutout_scale",
    "cutout_anchor": "cutout_anchor",
    "model": "model",
    "fps": "fps",
    "crf": "crf",
    "preset": "preset",
    "work": "work",
    "words": "words",
    "chunk": "chunk",
}
NUMBERS = ("start", "end", "from", "to", "seconds", "bubble_y", "font_size", "cutout_scale",
           "fps", "crf", "chunk")
BOOLEANS = ("cutout", "watermark", "brand_mark", "no_bubble")
BACKGROUNDS = ("plate-blur", "plate", "clip")
ANCHORS = ("band", "frame")


def _resolve(value, base):
    """A plan is self-contained: its inputs, captions and work dirs are relative to the plan."""
    if not value or not isinstance(value, str):
        return value
    if value.startswith(("http://", "https://")) or os.path.isabs(value):
        return value
    return os.path.abspath(os.path.join(base, value))


def _row(raw, index, path, seen_outputs, base_dir, plan_dir):
    where = "%s: row %d" % (path, index + 1)
    if not isinstance(raw, dict):
        raise SystemExit("%s must be an object" % where)
    unknown = sorted(set(raw) - set(ROW_KEYS))
    if unknown:
        raise SystemExit("%s has unknown key(s) %s; allowed: %s"
                         % (where, ", ".join(unknown), ", ".join(sorted(ROW_KEYS))))
    for required in ("in", "out"):
        if not raw.get(required):
            raise SystemExit('%s is missing "%s"' % (where, required))
    if raw.get("text") and raw.get("captions"):
        raise SystemExit("%s has both text and captions; a row uses one or the other" % where)
    if raw.get("words") is not None:
        for other in ("text", "captions"):
            if raw.get(other):
                raise SystemExit("%s has words together with %s; a row uses one or the other"
                                 % (where, other))
    if isinstance(raw.get("captions"), (list, tuple)):
        for position, item in enumerate(raw["captions"], 1):
            if not isinstance(item, dict):
                raise SystemExit("%s: captions entry %d must be an object, got %r"
                                 % (where, position, item))
    for key in NUMBERS:
        if raw.get(key) is not None:
            try:
                float(raw[key])
            except (TypeError, ValueError):
                raise SystemExit("%s: %s must be a number, got %r" % (where, key, raw[key]))
    for key in BOOLEANS:
        if raw.get(key) is not None and not isinstance(raw[key], bool):
            raise SystemExit("%s: %s must be true or false" % (where, key))
    if raw.get("background") is not None and raw["background"] not in BACKGROUNDS:
        raise SystemExit("%s: background must be one of %s" % (where, ", ".join(BACKGROUNDS)))
    if raw.get("cutout_anchor") is not None and raw["cutout_anchor"] not in ANCHORS:
        raise SystemExit("%s: cutout_anchor must be one of %s" % (where, ", ".join(ANCHORS)))
    out = raw["out"]
    if not os.path.isabs(out):
        out = os.path.join(base_dir, out)
    out = os.path.abspath(out)
    if out in seen_outputs:
        raise SystemExit("%s writes %s, which row %d already writes"
                         % (where, out, seen_outputs[out]))
    seen_outputs[out] = index + 1
    options = {ROW_KEYS[key]: value for key, value in raw.items() if key in ROW_KEYS}
    options["out"] = out
    if raw.get("words") is not None:
        document = {"words": raw["words"]}
        if raw.get("chunk") is not None:
            document["chunk"] = raw["chunk"]
        options["captions"] = document
        options.pop("words", None)
        options.pop("chunk", None)
    for key in ("inp", "captions", "work"):
        if key in options:
            options[key] = _resolve(options[key], plan_dir)
    return options


def load(path, out_dir=None):
    """Read and fully validate a plan. Nothing renders until every row is known to be sane."""
    if not os.path.exists(path):
        raise SystemExit("plan file not found: %s" % path)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as err:
        raise SystemExit("%s is not valid JSON: %s" % (path, err))
    raw_jobs = data.get("jobs") if isinstance(data, dict) else data
    if not isinstance(raw_jobs, list) or not raw_jobs:
        raise SystemExit('%s needs a non-empty "jobs" list' % path)
    plan_dir = os.path.dirname(os.path.abspath(path))
    base_dir = os.path.abspath(out_dir or plan_dir)
    seen = {}
    return [_row(raw, i, path, seen, base_dir, plan_dir) for i, raw in enumerate(raw_jobs)]


def run(jobs, build, defaults, out_dir, plan_path="plan"):
    """Render every row in order. The first failure names the row and stops the run."""
    os.makedirs(out_dir, exist_ok=True)
    total = len(jobs)
    written = []
    for index, options in enumerate(jobs, 1):
        final = options["out"]
        # keep the real extension so ffmpeg can pick a muxer, and keep ".part" so a half
        # written reel can never be mistaken for a finished one
        stem, ext = os.path.splitext(final)
        partial = stem + ".part" + (ext or ".mp4")
        args = dict(defaults)
        args.update(options)
        args["out"] = partial
        args["config"] = defaults.get("config")
        args["quiet_final"] = True
        print("[batch %d/%d] %s -> %s" % (index, total, options.get("inp"), final), flush=True)
        namespace = _namespace(args)
        try:
            build(namespace)
        except SystemExit as err:
            work = args.get("work") or (partial + ".work")
            kept = (" Its working directory is kept at %s." % work) if os.path.isdir(work) else ""
            raise SystemExit("batch stopped on row %d of %s (%s): %s\n"
                             "nothing after it was built; %d reel(s) completed.%s"
                             % (index, plan_path, options.get("inp"), err, len(written), kept))
        if not os.path.exists(partial):
            raise SystemExit("batch stopped on row %d of %s (%s): the build reported success but "
                             "wrote no file" % (index, plan_path, options.get("inp")))
        os.replace(partial, final)
        # the contact sheet was written beside the .part name, so move it to match the reel
        sheet_path = partial + ".sheet.png"
        if os.path.exists(sheet_path):
            os.replace(sheet_path, final + ".sheet.png")
        # a finished row leaves nothing behind in the output directory the user chose
        work = args.get("work") or (partial + ".work")
        if os.path.isdir(work) and not options.get("work"):
            shutil.rmtree(work, ignore_errors=True)
        size_mb = os.path.getsize(final) / 1e6
        print("[batch %d/%d] wrote %s (%.2f MB)" % (index, total, final, size_mb), flush=True)
        written.append(final)
    print("[batch] %d of %d reels written" % (len(written), total), flush=True)
    return written


def _namespace(values):
    from argparse import Namespace
    return Namespace(**values)
