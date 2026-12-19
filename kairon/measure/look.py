"""Where the face is, so crops and zooms follow the person."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ..media import IMAGE_EXT, RUNTIME

MODEL = RUNTIME / "models" / "yunet.onnx"


def faces(path, every=0.5) -> list:
    """[[t, cx, cy, height]] of the largest face, as fractions of the frame."""
    if not MODEL.exists():
        return []
    det, out = None, []
    for t, f in _pictures(path, every):
        k = 480 / max(f.shape[:2])
        f = cv2.resize(f, None, fx=k, fy=k)
        h, w = f.shape[:2]
        if det is None:
            det = cv2.FaceDetectorYN.create(str(MODEL), "", (w, h), 0.7)
        det.setInputSize((w, h))
        _, found = det.detect(f)
        if found is not None and len(found):
            x, y, fw, fh = max(found, key=lambda r: r[2] * r[3])[:4]
            out.append([round(t, 2), *(round(float(v), 3) for v in ((x + fw / 2) / w, (y + fh / 2) / h, fh / h))])
    return out


def _pictures(path, every):
    if Path(path).suffix.lower() in IMAGE_EXT:
        f = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
        if f is not None:
            yield 0.0, f
        return
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step, n = max(1, round(fps * every)), 0
    while cap.grab():
        if n % step == 0:
            ok, f = cap.retrieve()
            if not ok:
                break
            yield n / fps, f
        n += 1
    cap.release()
