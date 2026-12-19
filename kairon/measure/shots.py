"""Cuts, including the punch-in jump cuts that scene detectors miss, and colour. FFmpeg hands over tiny frames, so it is quick."""
from __future__ import annotations

import subprocess

import cv2
import numpy as np

from ..media import probe

SIDE = 72


def _frames(path, fps: float):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-an", "-vf", f"fps={fps},scale={SIDE}:{SIDE}:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    size = SIDE * SIDE * 3
    try:
        while len(b := p.stdout.read(size)) == size:
            yield np.frombuffer(b, np.uint8).reshape(SIDE, SIDE, 3)
    finally:
        p.stdout.close()
        p.wait()


def measure(path) -> dict:
    fps = min(probe(path)["fps"] or 30, 30)
    prev, diffs, look, n = None, [], [], 0
    for small in _frames(path, fps):
        lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
        diffs.append(float(np.abs(lab - prev).mean()) if prev is not None else 0.0)
        if n % max(1, round(fps / 2)) == 0:
            sat = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)[..., 1]
            look.append([lab[..., 0].mean() / 2.55, lab[..., 0].std() / 2.55, sat.mean() / 2.55, lab[..., 2].mean() - 128])
        prev, n = lab, n + 1
    d, cuts = np.array(diffs), []
    for i in range(1, len(d)):
        near = np.r_[d[max(0, i - 8):i], d[i + 1:i + 9]]
        # a cut is one frame that jumps far above its neighbours' usual movement and above an absolute floor
        if i > fps * 0.12 and d[i] > 3.0 and d[i] > 3.2 * (np.median(near) + 0.35) and d[i] >= near.max(initial=0):
            if not cuts or i - cuts[-1] > fps * 0.12:
                cuts.append(i)
    dur = n / fps
    t = [round(c / fps, 3) for c in cuts]
    lens = np.diff([0, *t, dur]) if dur else np.array([0.0])
    m = np.mean(look, axis=0) if look else [0] * 4
    return {"duration": round(dur, 2), "fps": round(fps, 2), "cuts": t, "shot_median": round(float(np.median(lens)), 2),
            "cuts_per_min": round(len(t) / dur * 60, 1) if dur else 0,
            "brightness": round(float(m[0]), 1), "contrast": round(float(m[1]), 1),
            "saturation": round(float(m[2]), 1), "warmth": round(float(m[3]), 1)}
