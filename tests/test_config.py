import json, os, sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelflow import config

ROOT = config.default_root()


def test_loads_and_resolves_assets():
    cfg = config.load(ROOT)
    assert os.path.isabs(cfg["assets"]["plate"])
    assert os.path.exists(cfg["assets"]["plate"])
    assert cfg["template"]["band"]["height"] > 0
    assert cfg["video"]["pix_fmt"] == "yuv420p"


def test_missing_config_fails_loudly(tmp_path):
    with pytest.raises(SystemExit) as err:
        config.load(str(tmp_path))
    assert "config.json" in str(err.value)


def test_missing_asset_fails_loudly(tmp_path):
    cfg = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
    cfg["assets"]["plate"] = "assets/does-not-exist.png"
    (tmp_path / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(SystemExit) as err:
        config.load(str(tmp_path))
    assert "missing" in str(err.value)


def test_the_packaged_brand_pack_loads():
    # What pip installs has to work with no checkout beside it.
    cfg = config.load(config.default_root())
    for key in ("plate", "mark", "font"):
        assert os.path.exists(cfg["assets"][key]), key
