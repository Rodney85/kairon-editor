"""One page to approve before anything is rendered: each line, what is on screen, and why."""
from __future__ import annotations

import base64
import html
import json
from pathlib import Path

from . import captions, edl, graphics, media, project
from .ingest import clip, clock


def _thumb(source: Path, out: Path, at=None) -> str:
    media.ff(["-v", "error", *(["-ss", f"{at:.2f}"] if at is not None else []), "-i", source, "-frames:v", "1", "-vf", "scale=-2:300", "-q:v", "5", out])
    return "data:image/jpeg;base64," + base64.b64encode(out.read_bytes()).decode()


def build(job: Path, name: str) -> Path:
    e = edl.load(job, name)
    errors, _ = edl.validate(job, e)
    if errors:
        raise SystemExit("Fix these first:\n  " + "\n  ".join(errors))
    work = job / "work"
    work.mkdir(exist_ok=True)
    tl, scenes = edl.timeline(e), e.get("graphics", [])
    stills = graphics.render(job, e, scenes, work, 0.4, still=True)
    words = edl.words_on_timeline(job, e)
    rows, n = [], 0
    for line in captions.cards(words, 16, 110):
        a, b = line[0]["s"], line[-1]["e"]
        s, t, _ = next((x for x in tl if x[1] <= (a + b) / 2 < x[1] + x[2]), tl[-1])
        c = clip(job, s["clip"])
        pics = [("Face" if c.get("faces") else "Footage", _thumb(Path(c["path"]), work / f"board-{n}.jpg", s["in"] + ((a + b) / 2 - t) * s.get("speed", 1)), s.get("reason", ""))]
        n += 1
        for r in e.get("broll", []):
            if r["at"] < b and r["at"] + edl.length(r) > a:
                x = clip(job, r["clip"])
                pics.append((f"B-roll {r['clip']}", _thumb(Path(x["path"]), work / f"board-{n}.jpg", None if x.get("still") else (r["in"] + r["out"]) / 2), r.get("reason", "")))
                n += 1
        for g, still in zip(scenes, stills):
            if g["at"] < b and g["at"] + g["for"] > a:
                label = {"over": "Small graphic", "half": "Half screen", "full": "Full screen"}[g["layout"]]
                pics.append((f"{label}: {g['component']}", _thumb(still, work / f"board-{n}.jpg"), g.get("reason", "")))
                n += 1
        fx = [x["file"] for x in e.get("sfx", []) if a <= x["at"] < b]
        figures = "".join(f"<figure><img src='{p}' alt=''><figcaption><b>{html.escape(k)}</b>{html.escape(why)}</figcaption></figure>" for k, p, why in pics)
        rows.append(f"<section><div class=line><time>{clock(a)}</time><p>{html.escape(' '.join(w['w'] for w in line))}</p>"
                    + (f"<small>Sound: {html.escape(', '.join(Path(x).stem for x in fx))}</small>" if fx else "") + f"</div><div class=pics>{figures}</div></section>")
    story = json.loads((job / "story.json").read_text("utf-8")) if (job / "story.json").exists() else {}
    need = "".join(f"<li>{html.escape(str(x))}</li>" for x in story.get("missing", []))
    total = tl[-1][1] + tl[-1][2]
    page = f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Storyboard: {html.escape(name)}</title>
<style>:root{{color-scheme:light dark;--bg:light-dark(#f6f4ef,#141517);--ink:light-dark(#1b1c1e,#efece5);--dim:light-dark(#62605a,#a19e96);--rule:light-dark(#dcd8ce,#2d2f33)}}
body{{margin:0 auto;max-width:1080px;padding:40px 20px 80px;background:var(--bg);color:var(--ink);font:16px/1.5 "Segoe UI",system-ui,sans-serif}}
h1{{font-size:30px;margin:0 0 6px;letter-spacing:-.02em}}header p{{margin:0 0 8px;max-width:65ch}}.dim,time,small,figcaption{{color:var(--dim)}}
section{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.5fr);gap:28px;padding:24px 0;border-top:1px solid var(--rule)}}
.line p{{font-size:20px;line-height:1.4;margin:4px 0 8px;text-wrap:pretty}}time,small{{font-size:13px;font-variant-numeric:tabular-nums}}
.pics{{display:flex;flex-wrap:wrap;gap:16px}}figure{{margin:0;width:170px}}img{{display:block;width:100%;max-height:260px;object-fit:contain;background:#0003;border-radius:6px}}figcaption{{font-size:13px;margin-top:6px;overflow-wrap:anywhere}}figcaption b{{display:block;color:var(--ink);font-weight:600}}
@media(max-width:700px){{section{{grid-template-columns:1fr;gap:12px}}figure{{width:calc(50% - 8px)}}}}</style>
<header><h1>{html.escape(job.name)}: {html.escape(name)}</h1><p>{html.escape(story.get('premise', ''))}</p>
<p class=dim>{total:.0f} seconds, {e['width']}x{e['height']}, {html.escape(e.get('feel', ''))} feel, {html.escape(str(e.get('finish', '')))} finish, project {html.escape(project.of(job).name)}</p>
{f'<p><b>Worth recording:</b></p><ul>{need}</ul>' if need else ''}</header>{''.join(rows)}</html>"""
    out = edl.edit_dir(job, name) / "storyboard.html"
    out.write_text(page, "utf-8")
    return out
