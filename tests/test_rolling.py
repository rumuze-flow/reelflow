"""Word-timed rolling captions: a word list becomes timed caption layers."""
import json, os, sys
import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelflow import captions, config, overlay

ROOT = config.default_root()


def words(*pairs):
    return [{"word": w, "start": s, "end": e} for w, s, e in pairs]


FIVE = words(("one", 0.0, 0.4), ("two", 0.5, 0.9), ("three", 1.0, 1.4),
             ("four", 1.5, 1.9), ("five", 2.0, 2.4))


def test_words_become_chunks_of_the_requested_size():
    layers = captions.words_layers(FIVE, chunk=2)
    assert [layer["text"] for layer in layers] == ["one two", "three four", "five"]


def test_each_chunk_shows_until_the_next_chunk_starts():
    layers = captions.words_layers(FIVE, chunk=2)
    assert [(layer["in"], layer["out"]) for layer in layers] == [(0.0, 1.0), (1.0, 2.0), (2.0, 2.4)]


def test_generated_layers_use_the_rolling_style_and_sit_on_top():
    layers = captions.words_layers(FIVE, chunk=3)
    assert all(layer["style"] == "rolling" for layer in layers)
    assert all(layer["z"] == 10 for layer in layers)


def test_a_word_list_can_be_a_captions_document():
    layers = captions.load({"words": FIVE, "chunk": 2})
    assert len(layers) == 3
    assert layers[0]["text"] == "one two"


def test_words_and_captions_together_are_rejected():
    with pytest.raises(SystemExit) as err:
        captions.load({"words": FIVE, "captions": [{"text": "x"}]})
    assert "words" in str(err.value) and "captions" in str(err.value)


def test_bad_word_entries_are_named():
    with pytest.raises(SystemExit) as err:
        captions.load({"words": [{"word": "ok", "start": 0, "end": 0.4},
                                 {"word": "backwards", "start": 2, "end": 1}]})
    assert "word 2" in str(err.value)
    with pytest.raises(SystemExit) as err:
        captions.load({"words": [{"start": 0, "end": 1}]})
    assert "word 1" in str(err.value)
    with pytest.raises(SystemExit) as err:
        captions.load({"words": [], "chunk": 2})
    assert "words" in str(err.value)
    with pytest.raises(SystemExit) as err:
        captions.load({"words": FIVE, "chunk": 0})
    assert "chunk" in str(err.value)


def test_words_are_sorted_by_start_time():
    shuffled = [FIVE[2], FIVE[0], FIVE[4], FIVE[1], FIVE[3]]
    layers = captions.words_layers(shuffled, chunk=5)
    assert layers[0]["text"] == "one two three four five"


def test_from_asr_reads_whisper_word_timings():
    payload = {"segments": [{"start": 0.0, "end": 1.0, "text": "a b",
                             "words": [{"word": "a", "start": 0.0, "end": 0.5},
                                       {"word": "b", "start": 0.5, "end": 1.0}]}]}
    parsed = captions.from_asr(payload)
    assert [w["word"] for w in parsed] == ["a", "b"]


def test_from_asr_splits_a_segment_without_word_timings():
    payload = [{"text": "a b c", "start": 0.0, "end": 1.5}]
    parsed = captions.from_asr(payload)
    assert [w["word"] for w in parsed] == ["a", "b", "c"]
    assert parsed[0]["start"] == 0.0 and parsed[-1]["end"] == 1.5
    assert parsed[1]["start"] == 0.5


def test_from_asr_rejects_a_transcript_it_cannot_read():
    with pytest.raises(SystemExit) as err:
        captions.from_asr({"nope": True})
    assert "word" in str(err.value).lower()


def test_rolling_style_is_white_with_a_black_outline_at_the_bottom():
    cfg = config.load(ROOT)
    image = overlay.build_caption(cfg, {"text": "لما المدير", "style": "rolling",
                                        "in": 0, "out": None})
    assert image.size == (1080, 1920)
    rgb = np.array(image)[..., :3]
    alpha = np.array(image)[..., 3]
    box = Image.fromarray(alpha).getbbox()
    assert box is not None, "rolling captions must draw something"
    assert abs((box[0] + box[2]) // 2 - 540) <= 45, "bottom-centre, not left or right"
    assert box[3] > 1920 * 0.6, "rolling captions belong near the bottom"
    ink = rgb[alpha > 200]
    assert ink[:, :3].max() > 225, "the glyphs are white"
    assert ink[:, :3].min() < 45, "and carry a black outline"


def test_a_long_chunk_wraps_instead_of_running_off_the_frame():
    cfg = config.load(ROOT)
    short = overlay.build_caption(cfg, {"text": "كلمه", "style": "rolling", "in": 0, "out": None})
    long_text = " ".join(["كلمه"] * 9)
    wrapped = overlay.build_caption(cfg, {"text": long_text, "style": "rolling",
                                          "in": 0, "out": None})
    short_box = Image.fromarray(np.array(short)[..., 3]).getbbox()
    long_box = Image.fromarray(np.array(wrapped)[..., 3]).getbbox()
    assert long_box[0] >= 0 and long_box[2] <= 1080, "must stay inside the frame"
    assert long_box[3] - long_box[1] > short_box[3] - short_box[1], "long text wraps onto more lines"
    assert long_box[3] - long_box[1] <= 3 * cfg["template"]["rolling"]["font_size"] + 40


def test_the_cli_converts_a_transcript_into_a_captions_document(tmp_path):
    from reelflow.cli import main
    transcript = tmp_path / "transcript.json"
    transcript.write_text(json.dumps({"segments": [{"start": 0.0, "end": 1.0, "text": "one two",
                                                    "words": [
                                                        {"word": "one", "start": 0.0, "end": 0.4},
                                                        {"word": "two", "start": 0.5, "end": 1.0}]}]}),
                          encoding="utf-8")
    out = tmp_path / "caps.json"
    main(["captions", "--from-json", str(transcript), "--chunk", "2", "--out", str(out)])
    document = json.loads(out.read_text(encoding="utf-8"))
    assert document["chunk"] == 2
    assert [w["word"] for w in document["words"]] == ["one", "two"]
    assert captions.load(document)[0]["text"] == "one two"
