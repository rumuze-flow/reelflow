import json, os


def default_root():
    """The brand pack that ships inside the package."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "defaults")


def load(root):
    """Load config.json and resolve asset paths, failing loudly if anything is missing."""
    path = os.path.join(root, "config.json")
    if not os.path.exists(path):
        raise SystemExit("config.json not found at %s" % path)
    with open(path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    cfg["_root"] = root
    for key, rel in list(cfg["assets"].items()):
        full = rel if os.path.isabs(rel) else os.path.join(root, rel)
        if not os.path.exists(full):
            raise SystemExit("asset '%s' is missing: %s" % (key, full))
        cfg["assets"][key] = full
    return cfg
