"""Named looks: one flag instead of a dozen template numbers.

A look is a small JSON file shipped in defaults/presets. It only carries the keys it wants to
change, so a look stays readable and a pack keeps everything else."""
import copy
import json
import os

PRESET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "defaults", "presets")
SECTIONS = ("template", "matte", "video")


def available():
    if not os.path.isdir(PRESET_DIR):
        return []
    return sorted(f[:-5] for f in os.listdir(PRESET_DIR) if f.endswith(".json"))


def load(name):
    path = os.path.join(PRESET_DIR, "%s.json" % name)
    if not os.path.exists(path):
        raise SystemExit("unknown look '%s'; available: %s" % (name, ", ".join(available()) or "none"))
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _merge(base, extra):
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = copy.deepcopy(value)


def apply(cfg, name):
    """Fold a named look into a loaded config. Returns the sections it touched."""
    look = load(name)
    touched = []
    for section in SECTIONS:
        if section in look:
            _merge(cfg.setdefault(section, {}), look[section])
            touched.append(section)
    unknown = [key for key in look if key not in SECTIONS]
    if unknown:
        raise SystemExit("look '%s' sets unknown section(s): %s" % (name, ", ".join(unknown)))
    return touched
