"""Hard checks on a finished video, and how closely it matches a learned style."""
from __future__ import annotations

import json
from pathlib import Path

import hashlib

from . import edl, feel, graphics, media, project, sound, type as ty
from .learn import measure_video

# smallest difference that matters, per dimension; examples that vary more than this widen it
TOL = {"shot_median": 0.5, "cuts_per_min": 5, "words_per_min": 20, "loudness": 2, "brightness": 8, "contrast": 5,
       "saturation": 8, "warmth": 4}


def checks(job: Path, name: str, video: Path) -> list:
    e, out = edl.load(job, name), []
    tl = edl.timeline(e)
    hold = e.get("tail_hold", 0)
    want = tl[-1][1] + tl[-1][2] + hold
    p = media.probe(video)

    def add(ok, what, detail):
        out.append((bool(ok), what, detail))

    add(abs(p["duration"] - want) < 0.12, "length", f"{p['duration']:.2f}s, planned {want:.2f}s")
    add(abs(p["video_duration"] - p.get("audio_duration", 0)) < 0.08, "sound and picture end together",
        f"{p['video_duration']:.2f}s / {p.get('audio_duration', 0):.2f}s")
    m = media.loudness(video)
    if float(m["input_i"]) > -70:
        add(abs(float(m["input_i"]) - e.get("loudness", -14)) < 1.5, "loudness", f"{m['input_i']} LUFS")
        add(float(m["input_tp"]) < -0.3, "no distortion", f"peak {m['input_tp']} dB")
    else:
        add(False, "has sound", "the result is silent")
    b = media.black_spans(video)
    add(not b, "no black frames", str(b) if b else "none")
    cut = [w for w in edl.validate(job, e)[1] if "cuts through" in w]
    add(not cut, "no clipped words", "; ".join(cut[:4]) or "none")
    add(hold >= 0.4, "ending is held", f"{hold}s")
    cap = e.get("captions") or {}
    if cap.get("on", True) and cap.get("mode") != "phrases":
        y = cap.get("y", 0.7)
        add(0.12 <= y <= (0.78 if e["height"] > e["width"] else 0.92), "captions clear of app buttons", f"at {y:.0%} of the height")
    return out + craft(job, name, e, want)


def craft(job: Path, name: str, e: dict, total: float) -> list:
    """The lessons, as rules. `exceptions` in edit.json ({"check": "why"}) lets one be broken on purpose."""
    out, house, cap = [], project.house(project.of(job)), e.get("captions") or {}
    when = lambda rows: ", ".join(f"{r['at']:.1f}s '{r['text'][:28]}'" for r in rows[:4])

    def add(bad, what, fine="yes"):
        why = e.get("exceptions", {}).get(what)
        out.append((not bad or bool(why), what, f"{bad} (allowed: {why})" if bad and why else bad or fine))

    faces = {ty.family(f) for f in house["fonts"].values()}
    if cap.get("on", True) and cap.get("mode") != "phrases":
        used = {ty.family(x) for x in (cap.get("font"), cap.get("hero_font"), (cap.get("accent") or {}).get("font")) if x}
        add(", ".join(sorted(used - faces)) and f"also uses {', '.join(sorted(used - faces))}", "one set of fonts", ", ".join(sorted(faces)))
    small = [t["text"][:24] for t in e.get("titles", []) if t.get("size", 99) < house["text"]["label"] * 1.7]
    add(", ".join(small), "no tiny text")
    p = edl.edit_dir(job, name) / "report.json"
    rows = json.loads(p.read_text("utf-8"))["phrases"] if p.exists() else []
    if cap.get("on", True) and (cap.get("mode") == "phrases" or e["height"] > e["width"]):
        if not rows:
            add("the words were never measured against the picture: use captions mode 'phrases'", "words can be read")
        else:
            add(when([r for r in rows if r["contrast"] < 4.5]), "words can be read", f"lowest contrast {min(r['contrast'] for r in rows)}:1")
            add(when([r for r in rows if r["face"] > 0.02]), "no words on a face")
            fixed = cap.get("place", [])
            add(when([r for r in rows if any(g["at"] < r["at"] + r["for"] - 0.05 and r["at"] < g["at"] + g["for"] - 0.05 for g in e.get("graphics", []))
                      and not any(a <= r["at"] < b for a, b, _ in fixed)]), "words never sit on a graphic unless given their own place")
            add(when([r for r in rows if r["for"] < house["reading"]["least"] - 0.1 or r["letters_per_second"] > house["reading"]["limit"] or r["whole_for"] < 0.8]), "every phrase stays long enough to read")
    add("; ".join(sound.problems(e, total)[:5]), "sound has a purpose", f"{len(e.get('sfx', []))} effects")
    segs = e["segments"]
    looks = {k for k, on in (("glitch", any(s.get("glitch") for s in segs)), ("paper", any(s.get("frame") for s in segs) or e.get("look") == "paper" and any(g["layout"] != "over" for g in e.get("graphics", []))),
                             ("colour wash", any((s.get("grade") or {}).get("tint") is not None for s in segs)), ("freeze", any(s.get("freeze") for s in segs)),
                             ("dark graphics", e.get("look", "dark") == "dark" and any(g["layout"] != "over" for g in e.get("graphics", [])))) if on}
    add(len(looks) > 2 and f"{len(looks)}: {', '.join(sorted(looks))}", "at most two special looks", ", ".join(sorted(looks)) or "none")
    quiet = [f"{t:.1f}s" for (s, t, d) in edl.timeline(e) if s.get("frame") == "card" and d > 1 and rows and not any(r["at"] < t + d - 0.3 and r["at"] + r["for"] > t + 0.3 for r in rows)]
    add(", ".join(quiet), "no empty screen")
    facts = [str(g["props"].get("label") or g["component"]) for g in e.get("graphics", []) if any(c.isdigit() for c in json.dumps({k: v for k, v in g.get("props", {}).items() if isinstance(v, (str, dict))})) and not g.get("source")]
    add(", ".join(facts), "every figure has a source")
    return out


def stamp(job: Path, name: str) -> str:
    return hashlib.sha1((edl.edit_dir(job, name) / "edit.json").read_bytes()).hexdigest()


def gate(job: Path, name: str) -> None:
    """The full render waits for a preview of this exact edit that passed, and for an honest look at it."""
    d = edl.edit_dir(job, name)
    g = json.loads((d / "gate.json").read_text("utf-8")) if (d / "gate.json").exists() else {}
    if g.get("edit") != stamp(job, name):
        raise SystemExit("This version has not been previewed. Run preview, look at the frames, fix, then render.")
    if not g.get("ok"):
        raise SystemExit("The preview failed its checks (scorecard.md). Fix them, or write why in edit.json under 'exceptions'.")
    r = d / "review.md"
    if not r.exists() or len(r.read_text("utf-8").split()) < 40 or r.stat().st_mtime < (d / "preview.mp4").stat().st_mtime:
        raise SystemExit(f"Look at the preview as a stranger, then write {r}: what is weak, what you fixed, what you could not judge.")


def against(style: dict, got: dict) -> list:
    rows = []
    for k, tol in TOL.items():
        ref = style["target"].get(k)
        if ref is None or got.get(k) is None:
            continue
        t = max(tol, 2 * style["spread"].get(k, 0))
        rows.append((k, ref, got[k], round(max(0, 100 - 50 * max(0, abs(got[k] - ref) / t - 0.25) / 0.75))))
    return rows


def report(job: Path, name: str, style_name=None, preview=False) -> bool:
    d = edl.edit_dir(job, name)
    video = d / ("preview.mp4" if preview else "final.mp4")
    if not video.exists():
        raise SystemExit(f"{video} does not exist yet")
    lines, ok = [f"# Scorecard: {job.name} / {name}", "", "## Checks"], True
    for good, what, detail in checks(job, name, video):
        ok &= good
        lines.append(f"- {'PASS' if good else 'FAIL'}  {what}: {detail}")
    remarks = feel.notes(job, edl.load(job, name))
    if remarks:
        lines += ["", "## Editor's notes (questions, not faults)", *(f"- {x}" for x in remarks)]
    style_name = style_name or edl.load(job, name).get("style")
    if style_name:
        st = json.loads((project.of(job) / "styles" / style_name / "style.json").read_text("utf-8"))
        rows = against(st, measure_video(video))
        lines += ["", f"## Match to style '{style_name}' (confidence {st['confidence']})", "| | example | yours | match |", "|---|---|---|---|"]
        lines += [f"| {k} | {r} | {g} | {s} |" for k, r, g, s in rows]
        if rows:
            worst = min(rows, key=lambda r: r[3])
            lines.append(f"\nOverall {sum(r[3] for r in rows) / len(rows):.0f}/100. Fix first: {worst[0]}. "
                         "This is style match only, not whether the video is good.")
    text = "\n".join(lines)
    (d / "scorecard.md").write_text(text, "utf-8")
    if preview:
        (d / "gate.json").write_text(json.dumps({"edit": stamp(job, name), "ok": bool(ok)}), "utf-8")
    print(text)
    return ok
