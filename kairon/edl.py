"""edit.json: the single source of truth for an edit. Draft it, validate it, map words onto it."""
from __future__ import annotations

import json
from pathlib import Path
from statistics import median

from .ingest import clip
from .measure import speech
from . import graphics, project
from .media import CFG, ROOT

SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}


def edit_dir(job: Path, name: str) -> Path:
    return job / "long" if name == "long" else job / "shorts" / name


# how much breathing room a draft keeps: (longest pause kept, seconds around speech, jump-cut zoom)
FEEL = {"natural": (1.1, 0.22, 1.0), "balanced": (0.6, 0.12, 1.1), "fast": (0.3, 0.06, 1.14)}


def _runs(ws: list, max_pause: float) -> list:
    """Word index runs to keep: fillers, false starts and long pauses split them."""
    drop = {k for i, j, _ in speech.retakes(ws) for k in range(i, j)}
    drop |= {k for k, w in enumerate(ws) if speech.norm(w["w"]) in speech.FILLERS}
    runs, run = [], []
    for k, w in enumerate(ws):
        if run and (k in drop or w["s"] - ws[run[-1]]["e"] > max_pause):
            runs.append(run)
            run = []
        if k not in drop:
            run.append(k)
    return runs + ([run] if run else [])


def at_camera_changes(s: dict, cuts: list) -> list:
    """Footage that already switches cameras is split there, so each shot is framed on its own face."""
    edges = [s["in"], *(c for c in cuts if s["in"] + 0.2 < c < s["out"] - 0.2), s["out"]]
    return [{**s, "in": round(a, 3), "out": round(b, 3)} for a, b in zip(edges, edges[1:])]


def draft(job: Path, name="long", size="9:16", ranges=None, style=None, feel=None) -> Path:
    """Mechanical first pass: drop dead air, fillers and false starts. Judgment comes after, by editing the file."""
    segs, who = [], project.settings(project.of(job))
    feel, style = feel or who.get("feel") or "balanced", style or who.get("style") or None
    max_pause, pad, jump = FEEL[feel]
    if not (job / "clips.json").exists():
        raise SystemExit(f"job '{job.name}' has no footage yet. Run ingest first.")
    index = json.loads((job / "clips.json").read_text("utf-8"))
    for cid, a, b in ranges or [(c, 0, 1e9) for c in index]:
        c = clip(job, cid)
        ws = [w for w in c["words"] if w["s"] >= a - 0.01 and w["e"] <= b + 0.01]
        if not ws:
            segs.append({"clip": cid, "in": round(a, 3), "out": round(min(b, c["duration"]), 3), "zoom": 1.0,
                         "reason": "no speech: b-roll, check it earns its place"})
            continue
        for r in _runs(ws, max_pause):
            before = ws[r[0] - 1]["e"] if r[0] else 0.0
            after = ws[r[-1] + 1]["s"] if r[-1] + 1 < len(ws) else c["duration"]
            segs.append({"clip": cid, "in": round(max(before, ws[r[0]]["s"] - pad, 0), 3),
                         "out": round(min(after, ws[r[-1]]["e"] + pad * 1.5, c["duration"]), 3), "zoom": 1.0,
                         "reason": "speech: " + " ".join(ws[k]["w"] for k in r)[:90]})
    segs = [part for s in segs for part in at_camera_changes(s, clip(job, s["clip"]).get("cuts", []))]
    for i, s in enumerate(segs):
        if i % 2 and s["clip"] == segs[i - 1]["clip"]:
            s["zoom"] = jump                     # alternate framing hides the jump cut
    w, h = SIZES[size]
    tall = h > w
    e = {"width": w, "height": h, "fps": CFG["fps"], "style": style, "feel": feel, "loudness": CFG["loudness"], "tail_hold": CFG["tail_hold"],
         "finish": who.get("finish") or "clean", "look": project.house(project.of(job))["look"],
         "captions": {"on": True, "mode": "phrases", "hero": [], "breaks": []} if tall else {"on": True, "words": 3 if tall else 6, "font": (who.get("fonts") or {}).get("main", "Poppins SemiBold"),
                      "size": 122 if tall else 70, "color": "#FFFFFF", "reveal": True, "y": 0.68 if tall else 0.88,
                      "accent": {"words": [], "font": (who.get("fonts") or {}).get("accent", "Instrument Serif"),
                                 "color": (who.get("colors") or {}).get("accent", "#E8B04A")}},
         "fix_words": {}, "titles": [], "music": [], "sfx": [], "segments": segs, "broll": [], "graphics": []}
    p = edit_dir(job, name) / "edit.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.replace(p.with_suffix(".previous.json"))
    p.write_text(json.dumps(e, indent=1, ensure_ascii=False), "utf-8")
    return p


def load(job: Path, name: str) -> dict:
    p = edit_dir(job, name) / "edit.json"
    if not p.exists():
        raise SystemExit(f"no edit called '{name}' yet. Run draft first.")
    return json.loads(p.read_text("utf-8"))


def length(s: dict) -> float:
    return (s["out"] - s["in"]) / s.get("speed", 1) + s.get("freeze", 0)


def frames(s: dict, fps: float) -> int:
    return round(length(s) * fps)


def cues(e: dict) -> list:
    """Music may be one track or a list of cues; gaps between cues are silence, on purpose."""
    m = e.get("music") or []
    return [m] if isinstance(m, dict) else m


def sound(x: dict) -> Path:
    """A path, or a name from the sound library such as "whoosh" or "whoosh-main"."""
    from . import sound as lib
    return lib.path(x)


def on_screen(s: dict, c: dict, focus: tuple, W: int, H: int):
    """Where the face lands in the finished frame, as fractions (x, y), or None."""
    near = [x for x in c.get("faces", []) if s["in"] - 0.3 <= x[0] <= s["out"] + 0.3]
    if not near or s.get("fit") == "blur":
        return None
    z = min(s.get("zoom", 1), s.get("zoom_to") or s.get("zoom", 1))
    k = max(W * z / c["width"], H * z / c["height"])
    iw, ih = c["width"] * k, c["height"] * k
    left, top = min(max(iw * focus[0] - W / 2, 0), iw - W), min(max(ih * focus[1] - H * 0.42, 0), ih - H)
    return (median(x[1] for x in near) * iw - left) / W, (median(x[2] for x in near) * ih - top) / H


def timeline(e: dict) -> list:
    """[(segment, start in the result, length)] snapped to whole frames, exactly as rendered."""
    out, n = [], 0
    for s in e["segments"]:
        k = frames(s, e["fps"])
        out.append((s, n / e["fps"], k / e["fps"]))
        n += k
    return out


def validate(job: Path, e: dict) -> tuple:
    errors, warnings, cache = [], [], {}
    if not e.get("segments"):
        errors.append("the edit has no segments")
    total, joins = sum(frames(s, e["fps"]) for s in e.get("segments", [])) / e["fps"], {}
    for a, b in zip(e.get("segments", []), e.get("segments", [])[1:]):
        if a["clip"] == b["clip"] and abs(a["out"] - b["in"]) < 0.01:          # speech runs straight on: nothing is cut off
            joins.setdefault(a["clip"], []).append(a["out"])
    for i, s in enumerate([*e.get("segments", []), *({"mute": True, **b, "cover": True} for b in e.get("broll", []))]):
        tag = f"{'b-roll' if s.get('cover') else 'segment'} {i if not s.get('cover') else i - len(e['segments'])} ({s.get('clip')} {s.get('in')}-{s.get('out')})"
        c = cache.get(s["clip"]) or cache.setdefault(s["clip"], clip(job, s["clip"]))
        if not Path(c["path"]).exists():
            errors.append(f"{tag}: original is missing: {c['path']}")
            continue
        if not 0 <= s["in"] < s["out"] <= c["duration"] + 0.05:
            errors.append(f"{tag}: times are outside the clip (0-{c['duration']:.2f})")
            continue
        if not all(1 <= s.get(k) <= 3 for k in ("zoom", "zoom_to") if s.get(k)) or not 0.5 <= s.get("speed", 1) <= 4:
            errors.append(f"{tag}: zoom must be 1-3 and speed 0.5-4")
            continue
        if s.get("cover") and not 0 <= s.get("at", -1) < total:
            errors.append(f"{tag}: 'at' must be inside the video (0-{total:.2f})")
            continue
        if not 0 <= s.get("freeze", 0) <= 5:
            errors.append(f"{tag}: freeze must be 0-5 seconds")
            continue
        if frames(s, e["fps"]) < 3:
            errors.append(f"{tag}: shorter than 3 frames")
        if not s.get("reason"):
            warnings.append(f"{tag}: no reason given")
        if s.get("mute"):
            continue
        for w in c["words"]:
            for edge in ("in", "out"):
                if w["s"] + 0.06 < s[edge] < w["e"] - 0.06 and not any(abs(s[edge] - x) < 0.01 for x in joins.get(s["clip"], ())):
                    warnings.append(f"{tag}: '{edge}' cuts through the word '{w['w']}' ({w['s']}-{w['e']})")
    from . import sound as lib
    for x, f in [*((m, lib.track(m)) for m in cues(e)), *((x, sound(x)) for x in e.get("sfx", []))]:
        if not f.exists():
            errors.append(f"sound file is missing: {x['file']}")
    known, taken = graphics.components() if e.get("graphics") else set(), []
    for i, g in enumerate(e.get("graphics", [])):
        tag = f"graphic {i} ({g.get('component')})"
        if g.get("component") not in known:
            errors.append(f"{tag}: unknown. Available: {', '.join(sorted(known))}")
        if g.get("layout") not in graphics.LAYOUTS:
            errors.append(f"{tag}: layout must be over, half or full")
        if not 0 <= g.get("at", -1) < total or not 0.5 <= g.get("for", 0) <= 20:
            errors.append(f"{tag}: needs 'at' inside the video and 'for' between 0.5 and 20 seconds")
            continue
        if any(a < g["at"] + g["for"] - 0.05 and g["at"] < b - 0.05 for a, b in taken):
            errors.append(f"{tag}: overlaps another graphic")
        taken.append((g["at"], g["at"] + g["for"]))
        if not g.get("reason"):
            warnings.append(f"{tag}: no reason given")
    return errors, warnings


def words_on_timeline(job: Path, e: dict) -> list:
    out, cache = [], {}
    fixes = {speech.norm(k): v for k, v in e.get("fix_words", {}).items()}
    for s, t0, length in timeline(e):
        if s.get("mute"):
            continue
        c = cache.get(s["clip"]) or cache.setdefault(s["clip"], clip(job, s["clip"]))
        sp = s.get("speed", 1)
        for w in c["words"]:
            if not s["in"] <= (w["s"] + w["e"]) / 2 < s["out"] or speech.norm(w["w"]) in speech.FILLERS:
                continue
            text = fixes.get(speech.norm(w["w"]), w["w"])
            if text:
                out.append({"w": text, "s": t0 + max(0, w["s"] - s["in"]) / sp, "e": min(t0 + length, t0 + (w["e"] - s["in"]) / sp)})
    return out
