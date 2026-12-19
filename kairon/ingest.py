"""Raw footage -> everything needed to decide the edit. Originals are only ever read."""
from __future__ import annotations

import json
from pathlib import Path

from . import media, project
from .measure import look, shots, speech


def clock(t: float) -> str:
    return f"{int(t // 60):02d}:{t % 60:05.2f}"


def ingest(job: Path, files: list, language=None, prefix="c") -> None:
    out = job / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    index_p = job / "clips.json"
    index = json.loads(index_p.read_text("utf-8")) if index_p.exists() else {}
    for f in (Path(p).resolve() for p in files):
        st = f.stat()
        stamp = [st.st_size, int(st.st_mtime)]
        cid = next((c for c, v in index.items() if v["path"] == str(f)), None) or f"{prefix}{len(index) + 1:02d}"
        if index.get(cid, {}).get("stamp") == stamp and (out / f"{cid}.json").exists():
            print(f"{cid} {f.name}: already analysed")
            continue
        info = media.probe(f)
        if not info["has_video"]:
            print(f"skipped {f.name}: no picture")
            continue
        print(f"{cid} {f.name}: {info['width']}x{info['height']} " + ("photo" if info.get("still") else f"{info['duration']:.1f}s")
              + (" [HDR, will be converted]" if info["hdr"] else "")
              + (" [uneven frame rate, will be fixed]" if info["variable_fps"] else ""), flush=True)
        tr = speech.transcribe(f, language) if info["has_audio"] and prefix == "c" else {"language": None, "words": []}
        quiet = media.silences(f) if info["has_audio"] else []
        speech.snap(tr["words"], quiet)
        data = {"id": cid, "path": str(f), "stamp": stamp, **info, **tr,
                "silences": quiet, "cuts": [] if info.get("still") else shots.measure(f)["cuts"],
                "faces": look.faces(f)}            # for a photo: one frame, one face
        (out / f"{cid}.json").write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        if info.get("still"):
            media.ff(["-v", "error", "-i", f, "-vf", "scale=700:-2", "-frames:v", "1", out / f"{cid}.jpg"])
        else:
            media.contact_sheet(f, out / f"{cid}.jpg", every=1.0 if prefix == "b" else 2.0)
        w = tr["words"]
        lines = [f"# {cid} {f.name} ({info['duration']:.1f}s, language {tr['language']})"]
        for i, j in speech.phrases(w, 0.6):
            gap = w[i]["s"] - (w[i - 1]["e"] if i else 0)
            if gap > 1.5:
                lines.append(f"    ... {gap:.1f}s without speech ...")
            lines.append(f"[{clock(w[i]['s'])}-{clock(w[j - 1]['e'])}] " + " ".join(x["w"] for x in w[i:j]))
        unsure = sorted({x["w"] for x in w if x["p"] < 0.45})
        if unsure:
            lines.append("\nCHECK THESE WORDS (low confidence): " + ", ".join(unsure))
        for i, j, text in speech.retakes(w):
            lines.append(f"POSSIBLE RETAKE {w[i]['s']:.2f}-{w[j - 1]['e']:.2f}: {text[:120]}")
        (out / f"{cid}.txt").write_text("\n".join(lines), "utf-8")
        index[cid] = {"path": str(f), "stamp": stamp, "duration": info["duration"]}
        index_p.write_text(json.dumps(index, indent=1, ensure_ascii=False), "utf-8")


def clip(job: Path, cid: str) -> dict:
    home = project.of(job) / "broll" if cid.startswith("b") else job       # b01, b02... live in the project's library
    p = home / "analysis" / f"{cid}.json"
    if not p.exists():
        raise SystemExit(f"clip '{cid}' is unknown. Run {'broll' if cid.startswith('b') else 'ingest'} first.")
    return json.loads(p.read_text("utf-8"))
