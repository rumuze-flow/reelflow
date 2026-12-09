"""Per-frame person matte: segmentation, cleanup, temporal stabilisation."""
import os

import cv2
import numpy as np
from PIL import Image


def segment(frames, outdir, model="u2net_human_seg", offset=0, names=None):
    """Write one alpha mask per frame. Returns the mask paths in frame order."""
    try:
        from rembg import new_session, remove
    except ImportError:
        raise SystemExit("cut-out needs rembg: pip install 'reelflow[cutout]'")
    os.makedirs(outdir, exist_ok=True)
    session = new_session(model)
    if names is None:
        names = [offset + i for i in range(1, len(frames) + 1)]
    paths = []
    for i, frame in zip(names, frames):
        mask = remove(Image.open(frame), session=session, only_mask=True).convert("L")
        out = os.path.join(outdir, "%04d.png" % (offset + i))
        mask.save(out)
        paths.append(out)
        if i % 20 == 0:
            print("  matte %d/%d" % (i, len(frames)), flush=True)
    return paths


def clean(mask_paths, size, largest_region=True, fill_holes=True, grow_px=4):
    """Keep the subject, drop stray blobs, and restrict soft alpha to that silhouette."""
    height, width = size
    stack = np.zeros((len(mask_paths), height, width), dtype=np.uint8)
    kernel = np.ones((grow_px * 2 + 1, grow_px * 2 + 1), np.uint8)
    for i, path in enumerate(mask_paths):
        alpha = np.array(Image.open(path).convert("L"))
        if alpha.shape != (height, width):
            alpha = np.array(Image.fromarray(alpha).resize((width, height), Image.BILINEAR))
        binary = (alpha > 128).astype(np.uint8)
        keep = binary
        if largest_region:
            count, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
            if count > 1:
                biggest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
                keep = (labels == biggest).astype(np.uint8)
        if fill_holes:
            probe = keep.copy()
            filler = np.zeros((height + 2, width + 2), np.uint8)
            cv2.floodFill(probe, filler, (0, 0), 1)
            keep = np.clip(keep + (probe == 0).astype(np.uint8), 0, 1)
        region = cv2.dilate(keep, kernel, iterations=1)
        stack[i] = (alpha * region).astype(np.uint8)
    return stack


def stabilise(stack, median_frames=3, feather_px=0.8, top_fade=55, bottom_fade=90,
              low=40.0, span=180.0):
    """Temporal median against flicker, contrast stretch, feather, and fades at cropped edges."""
    frames, height, width = stack.shape
    out = np.zeros((frames, height, width), dtype=np.float32)
    ramp = np.ones((height, 1), np.float32)
    if top_fade:
        ramp[:top_fade, 0] = np.linspace(0, 1, top_fade) ** 1.5
    if bottom_fade:
        ramp[-bottom_fade:, 0] = np.linspace(1, 0, bottom_fade) ** 1.6
    half = max(0, median_frames // 2)
    for i in range(frames):
        lo, hi = max(0, i - half), min(frames, i + half + 1)
        median = np.median(stack[lo:hi].astype(np.float32), axis=0)
        alpha = np.clip((median - low) / span, 0, 1)
        if feather_px:
            alpha = cv2.GaussianBlur(alpha, (0, 0), feather_px)
        out[i] = alpha * ramp
    diffs = np.abs(np.diff(out, axis=0)).mean(axis=(1, 2)) if frames > 1 else np.zeros(1)
    return out, {"flicker_mean": float(diffs.mean()), "flicker_max": float(diffs.max())}
