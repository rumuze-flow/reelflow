"""0.9.0: a music bed under a voice line, ducked, with fades, and the plain path untouched."""
import json
import os
import subprocess

import pytest

from reelflow import audio, config, media, render


def _tiny_pack(tmp_path, width=108, height=192, fps=12):
    root = tmp_path / "pack"
    root.mkdir(exist_ok=True)
    cfg = json.loads(json.dumps(config.load(config.default_root())))
    cfg["video"].update({"width": width, "height": height, "fps": fps})
    for key in ("assets",):
        cfg.pop(key, None)
    (root / "config.json").write_text(json.dumps({"video": cfg["video"], "audio": {}}))
    return cfg


def _frames(tmp_path, count=12, width=108, height=192):
    from PIL import Image
    d = tmp_path / "final"
    d.mkdir(exist_ok=True)
    for n in range(1, count + 1):
        Image.new("RGB", (width, height), (20, 30, 40)).save(d / ("%04d.png" % n))
    return d


def _wav(path, seconds=0.5, freq=440):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    "sine=frequency=%d:duration=%s" % (freq, seconds), str(path)], check=True)
    return path


def test_a_reel_without_music_keeps_the_plain_command(tmp_path, monkeypatch):
    cfg = _tiny_pack(tmp_path)
    frames = _frames(tmp_path)
    seen = {}
    monkeypatch.setattr(media, "run", lambda cmd, what: seen.setdefault("cmd", cmd))
    render.encode(str(frames), str(tmp_path / "clip.mp4"), str(tmp_path / "out.mp4"), cfg,
                  has_audio=True)
    cmd = seen["cmd"]
    assert "-filter_complex" not in cmd
    assert cmd.count("-map") == 2 and "1:a:0" in cmd


def test_music_is_looped_and_ducked_under_the_voice(tmp_path, monkeypatch):
    cfg = _tiny_pack(tmp_path)
    frames = _frames(tmp_path)
    seen = {}
    monkeypatch.setattr(media, "run", lambda cmd, what: seen.setdefault("cmd", cmd))
    render.encode(str(frames), str(tmp_path / "clip.mp4"), str(tmp_path / "out.mp4"), cfg,
                  has_audio=True, music=str(tmp_path / "bed.wav"), duration=1.0)
    cmd = seen["cmd"]
    assert "-stream_loop" in cmd, "a short bed has to repeat"
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "sidechaincompress" in graph
    assert "amix=inputs=2" in graph
    assert "afade=t=in" in graph and "afade=t=out" in graph


def test_music_alone_is_not_sidechained(tmp_path, monkeypatch):
    cfg = _tiny_pack(tmp_path)
    frames = _frames(tmp_path)
    seen = {}
    monkeypatch.setattr(media, "run", lambda cmd, what: seen.setdefault("cmd", cmd))
    render.encode(str(frames), str(tmp_path / "clip.mp4"), str(tmp_path / "out.mp4"), cfg,
                  has_audio=False, music=str(tmp_path / "bed.wav"), duration=1.0)
    graph = seen["cmd"][seen["cmd"].index("-filter_complex") + 1]
    assert "sidechaincompress" not in graph
    assert "volume=" in graph and "afade=t=out" in graph


def test_a_voice_track_replaces_the_clip_audio(tmp_path, monkeypatch):
    cfg = _tiny_pack(tmp_path)
    frames = _frames(tmp_path)
    voice = _wav(tmp_path / "voice.wav")
    seen = {}
    monkeypatch.setattr(media, "run", lambda cmd, what: seen.setdefault("cmd", cmd))
    render.encode(str(frames), str(tmp_path / "clip.mp4"), str(tmp_path / "out.mp4"), cfg,
                  has_audio=False, voice=str(voice))
    cmd = seen["cmd"]
    assert str(voice) in cmd
    assert "1:a:0" in cmd and "-filter_complex" not in cmd


def test_fades_shrink_on_a_short_reel():
    opts = audio.settings({})
    fade_in, fade_out, start = audio.fades(opts, 1.0)
    assert fade_in == 0.25 and fade_out == 0.25 and start == 0.75
    fade_in, fade_out, start = audio.fades(opts, 10.0)
    assert fade_in == opts["fade_in"] and abs(start - (10.0 - opts["fade_out"])) < 1e-9


def test_a_gain_flag_moves_the_bed():
    assert audio.settings({}, music_gain_db=-20)["music_gain_db"] == -20.0
    assert audio.settings({"audio": {"music_gain_db": -18}})["music_gain_db"] == -18.0


def test_music_actually_renders_under_the_picture(tmp_path):
    cfg = _tiny_pack(tmp_path)
    frames = _frames(tmp_path)
    bed = _wav(tmp_path / "bed.wav", seconds=0.3)
    clip = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    "testsrc=size=108x192:rate=12:duration=1", "-f", "lavfi", "-i",
                    "sine=frequency=220:duration=1", "-shortest", "-pix_fmt", "yuv420p",
                    str(clip)], check=True)
    out = tmp_path / "reel.mp4"
    render.encode(str(frames), str(clip), str(out), cfg, has_audio=True,
                  music=str(bed), duration=1.0)
    info = media.probe(str(out))
    assert os.path.getsize(out) > 0
    assert info["has_audio"], "the reel must carry the mixed audio"
    assert abs(info["duration"] - 1.0) < 0.25, "the reel keeps the picture's length, not the bed's"
