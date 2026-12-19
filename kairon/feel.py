"""Notes an experienced editor would raise. Questions, not failures: breaking a rule on purpose is fine."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import edl
from .ingest import clip
from .render import focus


def beats(path) -> dict:
    """Tempo, beats, and where a song dips or lifts: natural places to change scene."""
    import librosa
    from .media import pcm
    y = np.frombuffer(pcm(path, 22050), np.int16).astype(np.float32) / 32768
    tempo, b = librosa.beat.beat_track(y=y, sr=22050, units="time")
    sec = 22050
    e = np.array([np.sqrt(np.mean(y[i:i + sec * 2] ** 2)) for i in range(0, max(1, len(y) - sec * 2), sec // 2)]) + 1e-6
    db, dips, lifts = 20 * np.log10(e), [], []
    for i in range(4, len(db)):
        d = db[i] - db[i - 4]
        for hit, bag in ((d < -5, dips), (d > 5, lifts)):
            if hit and (not bag or i * 0.5 - bag[-1] > 4):
                bag.append(round(i * 0.5, 1))
    return {"bpm": round(float(np.atleast_1d(tempo)[0]), 1), "beats": [round(float(x), 2) for x in b], "dips": dips, "lifts": lifts}


def notes(job: Path, e: dict) -> list:
    out, tl, cache = [], edl.timeline(e), {}
    total = tl[-1][1] + tl[-1][2]
    changes = sorted({0.0, *(t for _, t, _ in tl), *(x for b in e.get("broll", []) for x in (b["at"], b["at"] + edl.length(b))),
                      *(x for g in e.get("graphics", []) for x in (g["at"], g["at"] + g["for"]))})
    lens = np.diff([*[c for c in changes if c < total], total])
    longest = int(np.argmax(lens))
    if len(lens) >= 6 and lens.std() / lens.mean() < 0.35:
        out.append(f"Pace: every shot is about {lens.mean():.1f}s. Where are the big and the quiet moments?")
    if lens[longest] > 10:
        out.append(f"{lens[longest]:.0f}s without a visual change from {changes[longest]:.0f}s. Fine if it holds; otherwise b-roll or a slow push.")
    if len(tl) >= 5 and np.mean([abs(a[0].get("zoom", 1) - b[0].get("zoom", 1)) > 0.02 for a, b in zip(tl, tl[1:])]) > 0.7:
        out.append("The framing changes at nearly every cut. Emphasis everywhere is emphasis nowhere.")
    prev = None
    for s, t, _ in tl:
        c = cache.get(s["clip"]) or cache.setdefault(s["clip"], clip(job, s["clip"]))
        x = (edl.on_screen(s, c, focus(s, c), e["width"], e["height"]) or [None])[0]
        if prev is not None and x is not None and abs(x - prev) > 0.3:
            out.append(f"Eye trace: the face jumps across the screen at {t:.1f}s.")
        prev = x
    shown = sum(g["for"] for g in e.get("graphics", []) if g["layout"] != "over")
    if shown > total * 0.6:
        out.append(f"Graphics hide or shrink the speaker for {shown / total:.0%} of the video. Is this still their story?")
    fx = e.get("sfx", [])
    if len(fx) > max(3, total / 4):
        out.append(f"{len(fx)} sound effects in {total:.0f}s. Keep the ones that mean something.")
    if total > 20 and not (any(s.get("freeze") for s, _, _ in tl) or len(edl.cues(e)) > 1 or e.get("broll") or e.get("graphics")):
        out.append("No moment of contrast yet: a silence, a freeze, a change of music or scene. One is enough.")
    return out
