"""Example videos -> a reusable style card, measured rather than guessed."""
from __future__ import annotations

import json
from pathlib import Path
from statistics import mean, pstdev

import cv2
import numpy as np

from . import media
from .measure import shots, speech

KEYS = ("shot_median", "cuts_per_min", "words_per_min", "loudness", "brightness", "contrast", "saturation", "warmth")


def shot_sheets(path, cuts: list, duration: float, out: Path, per_page=40, cols=8, width=300) -> int:
    """One labelled frame from the middle of every shot, so the whole edit can be read like a storyboard."""
    edges = [0, *cuts, duration]
    cap = cv2.VideoCapture(str(path))
    tiles = []
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        cap.set(cv2.CAP_PROP_POS_MSEC, (a + b) / 2 * 1000)
        ok, f = cap.read()
        if not ok:
            continue
        f = cv2.resize(f, (width, round(width * f.shape[0] / f.shape[1])))
        cv2.rectangle(f, (0, 0), (190, 20), (0, 0, 0), -1)
        cv2.putText(f, f"{i + 1}  {int(a // 60)}:{a % 60:04.1f}  {b - a:.1f}s", (4, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(f)
    cap.release()
    pages = [tiles[i:i + per_page] for i in range(0, len(tiles), per_page)]
    for n, page in enumerate(pages, 1):
        page += [np.zeros_like(page[0])] * (-len(page) % cols)
        img = np.vstack([np.hstack(page[i:i + cols]) for i in range(0, len(page), cols)])
        cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tofile(str(out.with_name(f"{out.name}-shots-{n}.jpg")))
    return len(pages)


def measure_video(path, transcript: Path | None = None, words: list | None = None) -> dict:
    m = shots.measure(path)
    if media.probe(path)["has_audio"]:
        loud = float(media.loudness(path)["input_i"])
        if loud > -70:
            m["loudness"] = loud
        w = words or speech.transcribe(path)["words"]
        if transcript:
            transcript.write_text("\n".join(f"[{w[i]['s']:.1f}-{w[j - 1]['e']:.1f}] " + " ".join(x["w"] for x in w[i:j])
                                            for i, j in speech.phrases(w, 0.5)), "utf-8")
        if len(w) >= 8:
            m["words_per_min"] = round(len(w) / (w[-1]["e"] - w[0]["s"]) * 60, 1)
            m["first_word_at"] = w[0]["s"]
            m["opening_words"] = " ".join(x["w"] for x in w if x["s"] < w[0]["s"] + 4)
    return m


def _site_words(y, info: dict) -> list | None:
    """Word timings from the site's own captions: seconds instead of minutes. None if it has no word-level ones."""
    auto = info.get("automatic_captions") or {}
    key = next((k for k in auto if k.endswith("-orig")), info.get("language"))
    track = next((t for t in auto.get(key, []) if t.get("ext") == "json3"), None)
    if not track:
        return None
    try:
        events = json.loads(y.urlopen(track["url"]).read())["events"]
    except Exception:
        return None
    out = []
    for e in events:
        for s in e.get("segs", []):
            t = s.get("utf8", "").strip()
            if t and not t.startswith("["):
                at = (e["tStartMs"] + s.get("tOffsetMs", 0)) / 1000
                out += [{"w": w, "s": round(at, 2), "e": round(at + 0.35, 2), "p": 1} for w in t.split()]
    for a, b in zip(out, out[1:]):
        a["e"] = min(a["e"], max(b["s"], a["s"] + 0.02))
    return out if len({w["s"] for w in out}) > len(out) * 0.6 else None


def fetch(src: str, into: Path) -> tuple:
    """(file, words or None)"""
    if not src.lower().startswith(("http://", "https://")):
        return Path(src).resolve(), None
    import yt_dlp
    into.mkdir(parents=True, exist_ok=True)
    opts = {"quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True, "js_runtimes": {"node": {}}, "merge_output_format": "mp4",
            "format": "bv*[height<=720]+ba/b", "outtmpl": str(into / "%(id)s.%(ext)s")}
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(src)
            return Path(info["requested_downloads"][0]["filepath"]), _site_words(y, info)
    except Exception as e:
        raise SystemExit(f"Could not download {src}. Save the video yourself and put it in the project's references folder.\n{str(e)[-300:]}")


def learn(project_dir: Path, name: str, sources: list) -> Path:
    """Adding sources to a style that exists extends it."""
    d = project_dir / "styles" / name
    (d / "sheets").mkdir(parents=True, exist_ok=True)
    old = json.loads((d / "style.json").read_text("utf-8"))["examples"] if (d / "style.json").exists() else []
    got = [x for x in old if x["source"] not in sources]
    for s in sources:
        f, words = fetch(s, media.RUNTIME / "references" / project_dir.name)
        print(f"measuring {f.name}" + (" (using the site's captions)" if words else ""), flush=True)
        m = measure_video(f, d / f"{f.stem}.txt", words)
        media.contact_sheet(f, d / "sheets" / f"{f.stem}.jpg", every=0.5 if m["duration"] < 30 else 1.5)
        shot_sheets(f, m["cuts"], m["duration"], d / "sheets" / f.stem)
        got.append({"source": s, **m})
    vals = {k: [g[k] for g in got if k in g] for k in KEYS}
    cuts = sum(len(g["cuts"]) for g in got)
    style = {"name": name, "confidence": "OK" if len(got) >= 3 and cuts >= 20 else "LOW", "videos": len(got),
             "seconds": round(sum(g["duration"] for g in got), 1), "target": {k: round(mean(v), 2) for k, v in vals.items() if v},
             "spread": {k: round(pstdev(v), 2) for k, v in vals.items() if v}, "examples": got}
    (d / "style.json").write_text(json.dumps(style, indent=1, ensure_ascii=False), "utf-8")
    print(json.dumps({k: style[k] for k in ("confidence", "target", "spread")}, indent=1))
    print(f"Now look at {d / 'sheets'} and write guide.md there.")
    return d
