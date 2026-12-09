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


def test_the_shipped_pack_encodes_1080x1920_with_a_fast_preset():
    video = config.load(config.default_root())["video"]
    assert (video["width"], video["height"]) == (1080, 1920)
    assert video["preset"] == "veryfast", "a one-command run should not sit in a slow encode"


def test_encode_refuses_frames_that_do_not_match_the_frame_size(tmp_path):
    from PIL import Image
    from reelflow import render
    frames = tmp_path / "final"
    frames.mkdir()
    Image.new("RGB", (360, 640), (0, 0, 0)).save(frames / "0001.png")
    cfg = config.load(config.default_root())
    with pytest.raises(SystemExit) as err:
        render.encode(str(frames), str(frames / "0001.png"), str(tmp_path / "out.mp4"), cfg)
    message = str(err.value)
    assert "360x640" in message and "1080x1920" in message


def test_a_resumed_overlay_times_each_frame_by_its_number(tmp_path):
    from PIL import Image
    from reelflow import render
    comp = tmp_path / "comp"
    comp.mkdir()
    for number in (5, 6):
        Image.new("RGB", (40, 40), (0, 0, 0)).save(comp / ("%04d.png" % number))
    static = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    layer = {"in": 0.0, "out": 0.4, "z": 1}
    caption = Image.new("RGBA", (40, 40), (255, 0, 0, 255))
    out = tmp_path / "final"
    render.overlay_frames([str(comp / "0005.png"), str(comp / "0006.png")], static,
                          [(layer, caption)], 12, str(out))
    assert sorted(os.listdir(out)) == ["0005.png", "0006.png"]
    assert Image.open(out / "0005.png").convert("RGB").getpixel((20, 20)) == (255, 0, 0)
    assert Image.open(out / "0006.png").convert("RGB").getpixel((20, 20)) == (0, 0, 0)


def test_frame_size_reads_the_band_size(tmp_path):
    from PIL import Image
    path = tmp_path / "band.png"
    Image.new("RGB", (12, 34), (0, 0, 0)).save(path)
    assert cli._frame_size(str(path)) == (12, 34)


def test_every_build_option_has_a_batch_default():
    """`reel batch` builds its rows from BUILD_DEFAULTS, so a flag that is not there crashes every
    plan. That shipped in 0.7.0 and this is the test that would have caught it."""
    parser = cli.make_parser()
    build = next(action for action in parser._actions
                 if getattr(action, "choices", None) and "build" in action.choices) \
        .choices["build"]
    missing = [action.dest for action in build._actions
               if action.dest != "help" and action.dest not in cli.BUILD_DEFAULTS]
    assert missing == [], "batch defaults are missing %s" % missing


def test_a_short_reel_still_gets_a_contact_sheet(tmp_path):
    """Ten slots over a one second reel used to seek past the last frame and crash the batch."""
    import subprocess
    from reelflow import sheet
    reel = tmp_path / "short.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    "testsrc=size=180x320:rate=15:duration=1", "-pix_fmt", "yuv420p", str(reel)],
                   check=True)
    out = sheet.write(str(reel), str(tmp_path / "short.sheet.png"), cols=5, rows=2, tile_width=90)
    from PIL import Image
    assert Image.open(out).size[0] == 450


def test_a_patch_blurs_a_box_out_of_the_footage(tmp_path):
    """A channel bug is burned into fixed pixels, so the look can name a box to blur."""
    import numpy as np
    from PIL import Image
    from reelflow import render
    src = tmp_path / "band.png"
    board = (np.indices((60, 90)).sum(axis=0) % 2) * 255
    Image.fromarray(board.astype("uint8")).convert("RGB").save(src)
    out = tmp_path / "out"
    cfg = {"video": {"width": 90, "height": 60}, "template": {"band": {"y": 0, "height": 60}}}
    plate = Image.new("RGB", (90, 60), (0, 0, 0))
    render.composite([str(src)], plate, cfg, str(out), alpha=None, background="clip", offset=0,
                     patches=[{"x": 10, "y": 10, "width": 30, "height": 20, "blur": 5}])
    frame = np.asarray(Image.open(out / "0001.png").convert("L")).astype("int16")
    patched = frame[12:28, 12:38]
    untouched = frame[40:56, 50:80]
    assert patched.std() < untouched.std() / 2, "the patched box should be much smoother"


def test_a_patch_spec_is_read_and_refused_when_malformed():
    assert cli.parse_patch("70:455:115:55:7") == {"x": 70, "y": 455, "width": 115, "height": 55,
                                                  "blur": 7.0}
    assert cli.parse_patch("0:0:10:10")["width"] == 10
    with pytest.raises(SystemExit):
        cli.parse_patch("70:455:115")
    with pytest.raises(SystemExit):
        cli.parse_patch("a:b:c:d")
