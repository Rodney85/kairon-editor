"""Animated scenes, drawn by Remotion. Each is rendered once and reused until its content changes."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

from . import project
from .media import ROOT, RUNTIME, MediaError

HOME = ROOT / "graphics" / "remotion"
LAYOUTS = ("over", "half", "full")


def components() -> set:
    kit = (HOME / "src" / "kit.tsx").read_text("utf-8")
    return set(re.findall(r"^export const ([A-Z]\w+): Scene", kit, re.M)) | {p.stem for p in (HOME / "src" / "custom").glob("*.tsx")}


def size(e: dict, layout: str) -> tuple:
    W, H = e["width"], e["height"]
    if layout != "half":
        return W, H
    return (W, H // 2) if H > W else (W // 2, H)


def _spec(g: dict, e: dict, theme: dict, out: Path, scale: float, still=False) -> dict:
    w, h = size(e, g["layout"])
    fps = e["fps"] / 2 if scale < 1 and not still else e["fps"]          # previews draw every second frame: half the wait
    return {"component": g["component"], "props": g.get("props", {}), "theme": theme, "layout": g["layout"], "width": w, "height": h,
            "fps": fps, "frames": max(3, round(g["for"] * fps)), "scale": scale, "alpha": g["layout"] == "over", "still": still, "out": str(out)}


def theme(job: Path, e: dict | None = None) -> dict:
    h = project.house(project.of(job))
    own = project.settings(project.of(job)).get("colors") or {}
    return {**h["looks"][(e or {}).get("look") or h["look"]], **own, "main": h["fonts"]["main"], "strong": h["fonts"]["strong"], "accentFont": h["fonts"]["accent"]}


def render(job: Path, e: dict, items: list, folder: Path, scale=1.0, still=False) -> list:
    """Files for each item, rendering only the ones that do not exist yet."""
    code = "".join(hashlib.sha1(p.read_bytes()).hexdigest() for p in sorted((HOME / "src").rglob("*.tsx")))
    t, todo, files = theme(job, e), [], []
    dark = project.house(project.of(job))["looks"]["dark"]          # a graphic over footage sits on a dark wash, so its text is light
    over = {**t, "ink": dark["ink"], "background": dark["background"], "accent": t.get("accent_over", t["accent"])}
    for g in items:
        ext = "png" if still else "mov" if g["layout"] == "over" else "mp4"
        spec = _spec(g, e, over if g["layout"] == "over" else t, Path(), scale, still)
        out = folder / f"gfx-{hashlib.sha1((json.dumps(spec, sort_keys=True) + code).encode()).hexdigest()[:16]}.{ext}"
        files.append(out)
        if not out.exists() and str(out) not in {x["out"] for x in todo}:
            todo.append({**spec, "out": str(out)})
    if todo:
        plan = folder / f"graphics-{os.getpid()}.json"
        plan.write_text(json.dumps({"bundle": str(RUNTIME / "bundle" / hashlib.sha1(code.encode()).hexdigest()[:12]), "scenes": todo}), "utf-8")
        r = subprocess.run(["node", "render.mjs", str(plan)], cwd=HOME, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "npm_config_cache": str(RUNTIME / "npm")})
        if r.returncode:
            raise MediaError("a graphic failed to render:\n" + "\n".join((r.stderr or r.stdout).strip().splitlines()[:14]))
    return files
