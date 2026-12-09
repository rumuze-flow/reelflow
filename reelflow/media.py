import json, os, shutil, subprocess


def need(binary):
    found = shutil.which(binary)
    if not found:
        raise SystemExit("required program not found on PATH: %s" % binary)
    return found


def run(cmd, what):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit("%s failed (exit %d)\ncommand: %s\n%s"
                         % (what, result.returncode, " ".join(cmd), result.stderr[-3000:]))
    return result


def probe(path):
    need("ffprobe")
    out = run(["ffprobe", "-v", "error", "-print_format", "json",
               "-show_format", "-show_streams", path], "ffprobe").stdout
    info = json.loads(out)
    streams = info.get("streams", [])
    video = [s for s in streams if s.get("codec_type") == "video"]
    if not video:
        raise SystemExit("no video stream in %s" % path)
    v = video[0]
    num, den = (v.get("avg_frame_rate") or "0/1").split("/")
    fps = float(num) / float(den) if float(den) else 0.0
    return {
        "duration": float(info["format"].get("duration", 0.0)),
        "width": int(v.get("width", 0)),
        "height": int(v.get("height", 0)),
        "fps": fps,
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
    }


def resolve_source(src, workdir):
    """Local file, or a public URL (Facebook/Instagram/YouTube share links) via yt-dlp."""
    if os.path.exists(src):
        return os.path.abspath(src)
    if not (src.startswith("http://") or src.startswith("https://")):
        raise SystemExit("input is neither an existing file nor a URL: %s" % src)
    need("yt-dlp")
    target = os.path.join(workdir, "source.mp4")
    run(["yt-dlp", "-q", "--no-warnings", "-f", "bv*+ba/b",
         "--merge-output-format", "mp4", "-o", target, src], "download")
    if not os.path.exists(target):
        raise SystemExit("yt-dlp finished but produced no file for %s" % src)
    return target


def extract_frames(path, width, height, outdir, fps=None, seconds=None):
    """Cover-crop every frame to width x height (aspect preserved, centre crop)."""
    need("ffmpeg")
    os.makedirs(outdir, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", path]
    if seconds:
        cmd += ["-t", str(seconds)]
    vf = "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (width, height, width, height)
    if fps:
        vf += ",fps=%s" % fps
    cmd += ["-vf", vf, os.path.join(outdir, "%04d.png")]
    run(cmd, "frame extraction")
    frames = sorted(os.path.join(outdir, f) for f in os.listdir(outdir) if f.endswith(".png"))
    if not frames:
        raise SystemExit("frame extraction produced nothing from %s" % path)
    return frames
