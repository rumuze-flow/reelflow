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

STYLES = ("bubble", "plain", "rolling")
ROLLING_Z = 10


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


def _word(raw, index, where):
    spot = "%s: word %d" % (where, index)
    if not isinstance(raw, dict):
        raise SystemExit("%s must be an object with word, start and end" % spot)
    text = (raw.get("word") or raw.get("text") or "").strip()
    if not text:
        raise SystemExit("%s has no word" % spot)
    start = _number(raw.get("start"), spot + " start")
    end = _number(raw.get("end"), spot + " end")
    if end <= start:
        raise SystemExit("%s: end (%.3f) must be after start (%.3f)" % (spot, end, start))
    return {"word": text, "start": start, "end": end}


def words_layers(words, chunk=3, style="rolling", z=ROLLING_Z):
    """Turn a word list into caption layers of `chunk` words each.

    A chunk stays on screen until the next chunk starts, so the line never blinks out
    between words; the last chunk ends with its last word."""
    ordered = sorted(words, key=lambda item: item["start"])
    layers = []
    for index in range(0, len(ordered), chunk):
        group = ordered[index:index + chunk]
        start = group[0]["start"]
        if index + chunk < len(ordered):
            end = ordered[index + chunk]["start"]
        else:
            end = group[-1]["end"]
        layers.append({"text": " ".join(item["word"] for item in group),
                       "in": start, "out": end, "style": style, "z": z})
    return layers


def _from_document(doc, where):
    words = doc.get("words")
    if not isinstance(words, list) or not words:
        raise SystemExit('%s needs a non-empty "words" list' % where)
    parsed = [_word(item, i, where) for i, item in enumerate(words, 1)]
    chunk = int(_number(doc.get("chunk", 3), where + " chunk"))
    if chunk < 1:
        raise SystemExit("%s: chunk must be 1 or more, got %d" % (where, chunk))
    style = doc.get("style", "rolling")
    if style not in STYLES:
        raise SystemExit("%s: style must be one of %s" % (where, ", ".join(STYLES)))
    depth = int(_number(doc.get("z", ROLLING_Z), where + " z"))
    return words_layers(parsed, chunk=chunk, style=style, z=depth)


def _split_segment(segment):
    """A segment with no word timings: split its text evenly across its span."""
    text = (segment.get("text") or "").strip()
    if not text:
        return []
    start = _number(segment.get("start", 0), "segment start")
    end = _number(segment.get("end", start), "segment end")
    tokens = text.split()
    step = (end - start) / float(len(tokens)) if tokens else 0.0
    return [{"word": token, "start": start + i * step, "end": start + (i + 1) * step}
            for i, token in enumerate(tokens)]


def from_asr(payload):
    """Read word timings out of a transcript from any ASR, without depending on one.

    Understands a whisper-style object with `segments[].words`, a flat list of
    `{word, start, end}`, and segments that only carry `text` plus a span."""
    raw = []
    if isinstance(payload, dict) and isinstance(payload.get("segments"), list):
        items = payload["segments"]
    elif isinstance(payload, dict) and isinstance(payload.get("words"), list):
        items = payload["words"]
    elif isinstance(payload, list):
        items = payload
    else:
        items = None
    if items is None:
        raise SystemExit('could not find any words in the transcript; expected "segments" with '
                         "word timings, or a list of {word, start, end}")
    for item in items:
        if not isinstance(item, dict):
            raise SystemExit("every transcript entry must be an object, got %r" % (item,))
        if isinstance(item.get("words"), list) and item["words"]:
            raw.extend(item["words"])
        elif item.get("text") and item.get("start") is not None:
            raw.extend(_split_segment(item))
        elif item.get("word"):
            raw.append(item)
    if not raw:
        raise SystemExit("could not find any word timings in the transcript")
    return [_word(item, i, "transcript") for i, item in enumerate(raw, 1)]


def load(source):
    """Read captions from a file path or an inline list of layers.

    A list is what a batch plan row carries, so a plan can hold its own lines without a
    second file. Either way every layer is validated here, before any frame is rendered."""
    if isinstance(source, dict):
        path = "inline captions"
        if "words" in source and "captions" in source:
            raise SystemExit('%s has both "words" and "captions"; a reel uses one or the other' % path)
        if "words" in source:
            return _from_document(source, path)
        raw = source.get("captions")
    elif isinstance(source, (list, tuple)):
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
        if isinstance(data, dict) and "words" in data:
            if "captions" in data:
                raise SystemExit('%s has both "words" and "captions"; a reel uses one or the other'
                                 % path)
            return _from_document(data, path)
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


def top(text, duration, style="bubble", z=100):
    """A line that sits at the top of the reel for its whole length, above every other layer."""
    if not text.strip():
        raise SystemExit("a top caption needs text")
    return {"text": text.strip(), "in": 0.0, "out": float(duration), "style": style, "z": z}
