"""Timed caption layers.

A reel can carry more than one line. Each layer has its own text, its own in and out
point, and optionally its own vertical position, size and style, so a reel can set up a
joke on one line and land it on another.

    {"captions": [
        {"text": "first line",  "in": 0.0, "out": 1.8},
        {"text": "the punchline", "in": 1.8, "out": 3.6, "y": 620, "font_size": 48}
    ]}
"""
import json
import os

STYLES = ("bubble", "plain")


def _number(value, where):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise SystemExit("%s must be a number, got %r" % (where, value))


def _layer(raw, index, path):
    where = "%s: caption %d" % (path, index + 1)
    if not isinstance(raw, dict):
        raise SystemExit("%s must be an object with at least a text field" % where)
    text = (raw.get("text") or "").strip()
    if not text:
        raise SystemExit("%s has no text" % where)
    start = _number(raw.get("in", 0), where + " in")
    if start < 0:
        raise SystemExit("%s: in must be zero or more, got %.3f" % (where, start))
    end = raw.get("out")
    end = None if end is None else _number(end, where + " out")
    if end is not None and end <= start:
        raise SystemExit("%s: out (%.3f) must be after in (%.3f)" % (where, end, start))
    layer = {"text": text, "in": start, "out": end, "style": raw.get("style", "bubble")}
    if raw.get("z") is not None:
        value = raw["z"]
        try:
            depth = int(value)
        except (TypeError, ValueError):
            raise SystemExit("%s: z must be a whole number, got %r" % (where, value))
        if float(value) != depth:
            raise SystemExit("%s: z must be a whole number, got %r" % (where, value))
        layer["z"] = depth
    else:
        layer["z"] = 0
    if layer["style"] not in STYLES:
        raise SystemExit("%s: style must be one of %s" % (where, ", ".join(STYLES)))
    for key in ("y", "font_size"):
        if raw.get(key) is not None:
            layer[key] = int(_number(raw[key], "%s %s" % (where, key)))
    if raw.get("color"):
        layer["color"] = str(raw["color"])
    return layer


def load(source):
    """Read captions from a file path or an inline list of layers.

    A list is what a batch plan row carries, so a plan can hold its own lines without a
    second file. Either way every layer is validated here, before any frame is rendered."""
    if isinstance(source, (list, tuple)):
        raw, path = list(source), "inline captions"
    else:
        path = source
        if not os.path.exists(path):
            raise SystemExit("captions file not found: %s" % path)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as err:
            raise SystemExit("%s is not valid JSON: %s" % (path, err))
        raw = data.get("captions") if isinstance(data, dict) else data
    if not isinstance(raw, list) or not raw:
        raise SystemExit('%s needs a non-empty "captions" list' % path)
    return [_layer(item, i, path) for i, item in enumerate(raw)]


def single(text, start=0.0, end=None):
    """The one-line case: `--text` with optional --start / --end."""
    text = (text or "").strip()
    if not text:
        raise SystemExit("--text is empty")
    start = 0.0 if start is None else float(start)
    if start < 0:
        raise SystemExit("--start must be zero or more")
    if end is not None and float(end) <= start:
        raise SystemExit("--end (%.3f) must be after --start (%.3f)" % (float(end), start))
    return {"text": text, "in": start, "out": None if end is None else float(end), "style": "bubble"}


def fit_to_duration(layers, duration):
    """An open out point means 'until the end of the reel'. A layer that starts after the
    reel ends would never be seen, so that is an error rather than a silent no-op."""
    for index, layer in enumerate(layers, 1):
        if layer["in"] >= duration:
            raise SystemExit("caption %d starts at %.2fs but the reel is %.2fs long"
                             % (index, layer["in"], duration))
        if layer["out"] is None or layer["out"] > duration:
            layer["out"] = duration
    return layers


def active(layers, t):
    """The layers visible at time t, in file order (later layers draw on top)."""
    return [layer for layer in layers
            if layer["in"] <= t and (layer["out"] is None or t < layer["out"])]
