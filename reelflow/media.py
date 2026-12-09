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


def window(start=0.0, seconds=None, to=None, duration=None):
    """Work out the slice of the source to render.

    `--from` moves the in point, `--to` is an absolute end, `--seconds` is a length. The
    slice starts at zero on the output timeline, so caption timings are always relative to
    the reel, never to the original clip."""
    start = 0.0 if start is None else float(start)
    if start < 0:
        raise SystemExit("--from must be zero or more, got %.3f" % start)
    if seconds is not None and to is not None:
        raise SystemExit("pass --seconds or --to, not both")
    if duration is not None and start >= duration:
        raise SystemExit("--from %.2fs is past the end of the source (%.2fs)" % (start, duration))
    if to is not None:
        to = float(to)
        if to <= start:
            raise SystemExit("--to (%.3f) must be after --from (%.3f)" % (to, start))
        if duration is not None and to > duration + 0.05:
            raise SystemExit("--to %.2fs is past the end of the source (%.2fs)" % (to, duration))
        return start, to - start
    if seconds is not None:
        seconds = float(seconds)
        if seconds <= 0:
            raise SystemExit("--seconds must be more than zero")
        return start, seconds
    if duration is None:
        return start, None
    return start, max(0.0, duration - start)


def extract_frames(path, width, height, outdir, fps=None, seconds=None, start=0.0):
    """Cover-crop every frame to width x height (aspect preserved, centre crop)."""
    need("ffmpeg")
    os.makedirs(outdir, exist_ok=True)
    if start:
        cmd = ["ffmpeg", "-y", "-v", "error", "-ss", "%.3f" % start, "-i", path]
    else:
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", path]
    if seconds:
        cmd += ["-t", "%.3f" % seconds]
    vf = "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (width, height, width, height)
    if fps:
        vf += ",fps=%s" % fps
    cmd += ["-vf", vf, os.path.join(outdir, "%04d.png")]
    run(cmd, "frame extraction")
    frames = sorted(os.path.join(outdir, f) for f in os.listdir(outdir) if f.endswith(".png"))
    if not frames:
        raise SystemExit("frame extraction produced nothing from %s" % path)
    return frames
