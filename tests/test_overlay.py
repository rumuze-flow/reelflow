import os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelflow import config, overlay

ROOT = config.default_root()


def test_overlay_is_full_frame_rgba():
    cfg = config.load(ROOT)
    ov = overlay.build(cfg, "اختبار النص")
    assert ov.size == (cfg["video"]["width"], cfg["video"]["height"])
    assert ov.mode == "RGBA"
    alpha = np.array(ov)[..., 3]
    assert alpha.max() > 200, "bubble/mark should be opaque somewhere"


def test_overlay_can_drop_watermark_and_mark():
    cfg = config.load(ROOT)
    with_marks = np.array(overlay.build(cfg, "نص"))[..., 3].sum()
    bare = np.array(overlay.build(cfg, "نص", watermark=False, brand_mark=False))[..., 3].sum()
    assert bare < with_marks


def test_long_caption_shrinks_to_fit():
    cfg = config.load(ROOT)
    ov = overlay.build(cfg, "سطر طويل جدا جدا جدا جدا جدا جدا جدا جدا جدا جدا جدا جدا")
    assert ov.size == (1080, 1920)


def test_font_follows_the_script():
    cfg = config.load(ROOT)
    arabic, direction, _ = overlay.font_for(cfg, "لما المدير يقولي")
    latin, latin_direction, _ = overlay.font_for(cfg, "when the boss says")
    assert direction == "rtl" and latin_direction == "ltr"
    assert arabic != latin
    assert latin.endswith("DejaVuSans-Bold.ttf")


def test_latin_caption_is_not_empty_boxes():
    cfg = config.load(ROOT)
    plain = overlay.build_caption(cfg, {"text": "hello there", "style": "plain", "in": 0, "out": None})
    alpha = np.array(plain)[..., 3]
    assert alpha.max() > 0
    # a font with no Latin glyphs draws hollow boxes: nearly no ink inside the line
    ink = (alpha > 128).sum()
    assert ink > 1500, "Latin text should draw real glyphs, not empty boxes"


def test_plain_text_is_light_on_a_dark_plate():
    cfg = config.load(ROOT)
    plain = overlay.build_caption(cfg, {"text": "hello there", "style": "plain", "in": 0, "out": None})
    rgb = np.array(plain)[..., :3]
    alpha = np.array(plain)[..., 3]
    glyph = rgb[alpha > 200]
    assert glyph.size and glyph.mean() > 180, "plain captions must not vanish into a dark plate"


def test_a_caption_can_override_its_colour():
    cfg = config.load(ROOT)
    red = overlay.build_caption(cfg, {"text": "hello", "style": "plain", "color": "#FF0000",
                                      "in": 0, "out": None})
    rgb = np.array(red)[..., :3]
    alpha = np.array(red)[..., 3]
    glyph = rgb[alpha > 200]
    assert glyph.mean(axis=0)[0] > glyph.mean(axis=0)[2]
