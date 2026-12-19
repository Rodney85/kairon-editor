"""Real recorded effects, placed by their peak and levelled against the voice. Rules: references/sound.md."""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import media
from .media import ROOT

LIBRARY, SR = ROOT / "library" / "sounds.json", 48000
# how loud a kind sits against the voice's loud syllables, in dB; and whether its peak or its start belongs on the moment
KINDS = {"whoosh": (-15, "peak"), "hit": (-7, "start"), "pop": (-15, "start"), "click": (-16, "start"), "tick": (-18, "start"),
         "riser": (-15, "peak"), "tape": (-17, "start"), "typing": (-20, "start"), "room": (-32, "start")}
MAX_PER_MINUTE = 8


def loud(x: np.ndarray) -> float:
    """dB of the loudest tenth of a second."""
    n = SR // 10
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    c = np.concatenate([[0.0], np.cumsum(x.astype(np.float64) ** 2)])
    p = (c[n:] - c[:-n])[::240] / n
    return float(10 * np.log10(p.max() + 1e-10))


def samples(path) -> np.ndarray:
    return np.frombuffer(media.pcm(path, SR), np.int16).astype(np.float32) / 32768


def measure() -> list:
    """Fill in what the mixer needs to know about each recording, and write the licence ledger."""
    rows = json.loads(LIBRARY.read_text("utf-8"))
    for r in rows:
        x = samples(ROOT / "library" / "sfx" / f"{r['name']}.ogg")
        env = np.convolve(np.abs(x), np.ones(480) / 480, "same")
        spec = np.abs(np.fft.rfft(x)) ** 2
        f = np.fft.rfftfreq(len(x), 1 / SR)
        r |= {"seconds": round(len(x) / SR, 3), "peak": round(int(env.argmax()) / SR, 3), "db": round(loud(x), 1),
              "bright": round(float((spec * f).sum() / (spec.sum() + 1e-12)))}
    LIBRARY.write_text(json.dumps(rows, indent=1), "utf-8")
    return rows


@lru_cache
def library() -> dict:
    return {r["name"]: r for r in json.loads(LIBRARY.read_text("utf-8"))}


def find(x: dict):
    """The library entry for a name such as 'whoosh-main', or for a kind such as 'whoosh' (None for a plain file)."""
    if Path(x["file"]).suffix:
        return None
    return library().get(x["file"])


def takes(kind: str) -> list:
    return sorted(n for n, r in library().items() if r["kind"] == kind)


def path(x: dict) -> Path:
    p = Path(x["file"])
    if p.suffix:
        return p
    if x["file"] in KINDS:
        return ROOT / "library" / "sfx" / f"{takes(x['file'])[0]}.ogg"
    return ROOT / "library" / "sfx" / f"{x['file']}.ogg"


def track(m: dict) -> Path:
    """A music file: a full path, or a name from library/music."""
    f = Path(m["file"])
    return f if f.is_absolute() else ROOT / "library" / "music" / f


def place(items: list, voice_db: float) -> list:
    """[(path, start, gain in dB, pan-safe filter)] with a different take each time a kind comes back."""
    out, used = [], {}
    for x in sorted(items, key=lambda i: i["at"]):
        if x["file"] in KINDS:
            have = takes(x["file"])
            k = used.get(x["file"], 0)
            used[x["file"]] = k + 1
            x = {**x, "file": have[k % len(have)]}
        r = find(x)
        if r is None:
            out.append((path(x), x["at"], x.get("gain_db", -12), "anull"))
            continue
        rel, anchor = KINDS[r["kind"]]
        lead = r["peak"] if anchor == "peak" or r["kind"] == "hit" and r["peak"] > 0.1 else 0.0
        # movement sounds share the range of speech, so they give way there; hits keep only their body
        tone = ("highpass=f=120,equalizer=f=2600:t=q:w=0.9:g=-5,lowpass=f=9000" if r["kind"] in ("whoosh", "riser", "tape")
                else "lowpass=f=5000" if r["kind"] == "hit" else "highpass=f=180,lowpass=f=11000")
        start = x["at"] - lead
        if start < 0:                                # it would have to begin before the video: drop its first part
            tone, start = f"atrim=start={-start:.3f},asetpts=PTS-STARTPTS,{tone}", 0.0
        out.append((path(x), start, voice_db + rel + x.get("level", 0) - r["db"], tone))
    return out


def voice_level(x: np.ndarray) -> float:
    """dB of the voice's louder syllables."""
    n = SR // 10
    p = (x[:len(x) // n * n].reshape(-1, n).astype(np.float64) ** 2).mean(1)
    return float(10 * np.log10(np.percentile(p, 90) + 1e-10))


def problems(e: dict, total: float) -> list:
    """What makes sound feel cheap: too much of it, the same take in a row, and effects nobody can explain."""
    fx, out = sorted(e.get("sfx", []), key=lambda i: i["at"]), []
    most = max(2, round(total / 60 * MAX_PER_MINUTE))
    if len(fx) > most:
        out.append(f"{len(fx)} effects in {total:.0f}s, at most {most}")
    out += [f"no reason given for '{x['file']}' at {x['at']:.1f}s" for x in fx if not x.get("reason")]
    out += [f"two effects within 0.6s at {b['at']:.1f}s" for a, b in zip(fx, fx[1:]) if b["at"] - a["at"] < 0.6]
    out += [f"'{x['file']}' is not in the library" for x in fx if not Path(x["file"]).suffix and x["file"] not in KINDS and x["file"] not in library()]
    return out


def ledger() -> None:
    p = ROOT / "library" / "LICENSES.csv"
    old = [r for r in csv.reader(p.read_text("utf-8").splitlines()) if r and not r[0].startswith(("sfx/", "music/"))] if p.exists() else []
    music = json.loads((ROOT / "library" / "music.json").read_text("utf-8"))
    rows = old + [[f"sfx/{r['name']}.ogg", r["source"], "CC0 1.0", r["by"]] for r in library().values()]
    rows += [[f"music/{m['file']}", m["source"], m["licence"], m["by"]] for m in music]
    with p.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
