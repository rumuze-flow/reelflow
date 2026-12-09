import json, os, sys
import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelflow import captions, config, overlay, render

ROOT = config.default_root()


def write(tmp_path, payload):
    path = tmp_path / "captions.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return str(path)


def test_load_reads_layers_in_order(tmp_path):
    path = write(tmp_path, {"captions": [
        {"text": "first", "in": 0, "out": 1.5},
        {"text": "second", "in": 1.5, "out": 3, "y": 620, "font_size": 48, "style": "plain"},
    ]})
    layers = captions.load(path)
    assert [layer["text"] for layer in layers] == ["first", "second"]
    assert layers[1]["y"] == 620 and layers[1]["font_size"] == 48 and layers[1]["style"] == "plain"


def test_missing_text_is_named(tmp_path):
    path = write(tmp_path, {"captions": [{"in": 0, "out": 1}]})
    with pytest.raises(SystemExit) as err:
        captions.load(path)
    assert "caption 1" in str(err.value) and "no text" in str(err.value)


def test_out_before_in_is_rejected(tmp_path):
    path = write(tmp_path, {"captions": [{"text": "x", "in": 2, "out": 1}]})
    with pytest.raises(SystemExit) as err:
        captions.load(path)
    assert "must be after" in str(err.value)


def test_bad_style_and_bad_json_are_rejected(tmp_path):
    path = write(tmp_path, {"captions": [{"text": "x", "style": "glow"}]})
    with pytest.raises(SystemExit):
        captions.load(path)
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    with pytest.raises(SystemExit) as err:
        captions.load(str(broken))
    assert "not valid JSON" in str(err.value)


def test_empty_list_is_rejected(tmp_path):
    path = write(tmp_path, {"captions": []})
    with pytest.raises(SystemExit):
        captions.load(path)


def test_fit_to_duration_fills_open_end_and_rejects_late_start():
    layers = [{"text": "a", "in": 0.0, "out": None}, {"text": "b", "in": 1.0, "out": 99.0}]
    captions.fit_to_duration(layers, 5.0)
    assert [layer["out"] for layer in layers] == [5.0, 5.0]
    with pytest.raises(SystemExit) as err:
        captions.fit_to_duration([{"text": "c", "in": 6.0, "out": None}], 5.0)
    assert "starts at" in str(err.value)


def test_active_respects_in_and_out():
    layers = [{"text": "a", "in": 0.0, "out": 1.0}, {"text": "b", "in": 1.0, "out": 2.0}]
    assert [l["text"] for l in captions.active(layers, 0.0)] == ["a"]
    assert [l["text"] for l in captions.active(layers, 0.999)] == ["a"]
    assert [l["text"] for l in captions.active(layers, 1.0)] == ["b"]
    assert captions.active(layers, 2.5) == []


def test_single_caption_timing_errors():
    assert captions.single("hello")["out"] is None
    with pytest.raises(SystemExit):
        captions.single("hello", start=2, end=1)
    with pytest.raises(SystemExit):
        captions.single("   ")


def test_caption_styles_render_differently():
    cfg = config.load(ROOT)
    bubble = overlay.build_caption(cfg, {"text": "نص", "style": "bubble", "in": 0, "out": None})
    plain = overlay.build_caption(cfg, {"text": "نص", "style": "plain", "in": 0, "out": None})
    assert bubble.size == plain.size == (1080, 1920)
    assert np.array(bubble)[..., 3].sum() > np.array(plain)[..., 3].sum()


def test_overlay_frames_shows_a_layer_only_inside_its_window(tmp_path):
    cfg = config.load(ROOT)
    frames = []
    for i in range(1, 7):
        path = tmp_path / ("%04d.png" % i)
        Image.new("RGB", (1080, 1920), (40, 50, 60)).save(path)
        frames.append(str(path))
    static = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    layer = {"text": "نص", "style": "bubble", "in": 1.0 / 30 * 2, "out": 1.0 / 30 * 4}
    image = overlay.build_caption(cfg, layer)
    out = tmp_path / "final"
    render.overlay_frames(frames, static, [(layer, image)], 30, str(out), offset=0)
    lit = [np.array(Image.open(out / ("%04d.png" % i))).max() > 100 for i in range(1, 7)]
    assert lit == [False, False, True, True, False, False]


def test_layers_carry_a_z_order_that_defaults_to_zero(tmp_path):
    path = write(tmp_path, {"captions": [{"text": "under"}, {"text": "over", "z": 5}]})
    layers = captions.load(path)
    assert layers[0]["z"] == 0
    assert layers[1]["z"] == 5


def test_z_must_be_a_whole_number(tmp_path):
    path = write(tmp_path, {"captions": [{"text": "a", "z": 1.5}]})
    with pytest.raises(SystemExit) as err:
        captions.load(path)
    assert "z" in str(err.value)


def test_load_accepts_an_inline_list_of_layers():
    layers = captions.load([{"text": "inline", "in": 0, "out": 1}])
    assert layers[0]["text"] == "inline"
    assert layers[0]["z"] == 0


def test_inline_list_still_names_a_bad_layer():
    with pytest.raises(SystemExit) as err:
        captions.load([{"text": "ok"}, {"in": 0}])
    assert "caption 2" in str(err.value)


def test_z_order_decides_what_is_on_top_not_file_order(tmp_path):
    cfg = config.load(ROOT)
    frames = []
    for i in range(1, 4):
        path = tmp_path / ("%04d.png" % i)
        Image.new("RGB", (1080, 1920), (0, 0, 0)).save(path)
        frames.append(str(path))
    top = {"text": "same line", "style": "plain", "color": "#0000FF", "z": 10,
           "in": 0, "out": None}
    bottom = {"text": "same line", "style": "plain", "color": "#FF0000", "z": 0,
              "in": 0, "out": None}
    static = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    out = tmp_path / "final"
    # file order puts the red layer last; z must still put the blue one on top
    render.overlay_frames(frames, static,
                          [(top, overlay.build_caption(cfg, top)),
                           (bottom, overlay.build_caption(cfg, bottom))],
                          30, str(out))
    rgb = np.array(Image.open(out / "0001.png"))[..., :3]
    lit = rgb[rgb.sum(axis=2) > 120]
    assert lit.size, "something should be drawn"
    assert lit[:, 2].mean() > lit[:, 0].mean(), "the higher z layer must win the overlap"
