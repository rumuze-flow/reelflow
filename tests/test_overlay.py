import os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelflow import config, overlay

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
