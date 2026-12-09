"""0.7.0: named looks, a top line, memory-safe chunking and a contact sheet."""
import json
import os

import pytest

from reelflow import captions, cli, config, presets, sheet


def test_a_look_is_shipped_and_listed():
    assert "meme" in presets.available()


def test_a_look_folds_into_a_loaded_config():
    cfg = config.load(config.default_root())
    presets.apply(cfg, "meme")
    assert cfg["template"]["rolling"]["font_size"] == 88
    assert cfg["template"]["watermark"]["size"] == 56
    assert cfg["matte"]["feather_px"] == 0.8


def test_a_look_leaves_untouched_keys_alone():
    cfg = config.load(config.default_root())
    before = cfg["video"]["width"]
    presets.apply(cfg, "meme")
    assert cfg["video"]["width"] == before


def test_an_unknown_look_names_the_ones_that_exist():
    with pytest.raises(SystemExit) as err:
        presets.load("no-such-look")
    assert "meme" in str(err.value)


def test_a_top_line_covers_the_whole_reel_and_sits_on_top():
    layer = captions.top("لما العميل يطلب تعديل", 12.5)
    assert layer["in"] == 0.0 and layer["out"] == 12.5
    assert layer["z"] > 10, "the top line draws above rolling captions"


def test_an_empty_top_line_is_refused():
    with pytest.raises(SystemExit):
        captions.top("   ", 3.0)


def test_the_memory_budget_can_be_set_and_is_sane(monkeypatch):
    monkeypatch.setenv("REELFLOW_MEMORY_BUDGET_MB", "256")
    assert cli.memory_budget() == 256 * 1024 * 1024
    monkeypatch.setenv("REELFLOW_MEMORY_BUDGET_MB", "nonsense")
    with pytest.raises(SystemExit):
        cli.memory_budget()


@pytest.fixture()
def sample_reel(tmp_path):
    import subprocess
    out = tmp_path / "reel.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    "testsrc=size=360x640:rate=12:duration=2", "-pix_fmt", "yuv420p", str(out)],
                   check=True)
    return out


def test_the_contact_sheet_tiles_frames_from_a_reel(tmp_path, sample_reel):
    out = tmp_path / "sheet.png"
    written = sheet.write(str(sample_reel), str(out), cols=3, rows=1, tile_width=120)
    assert os.path.exists(written)
    from PIL import Image
    size = Image.open(written).size
    assert size[0] == 360 and size[1] > 0
