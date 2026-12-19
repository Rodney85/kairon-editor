"""Kairon-Editor commands. Videos are written project/video, for example personal/week-51."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

from . import media, project

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def doctor() -> int:
    ok = True

    def line(good, what, fix=""):
        nonlocal ok
        ok &= bool(good)
        print(f"{'OK  ' if good else 'FIX '} {what}{'' if good else ' -> ' + fix}")

    for t in ("ffmpeg", "ffprobe", "node"):
        line(shutil.which(t), t, "install it and reopen the terminal")
    for m in ("faster_whisper", "cv2", "numpy", "yaml", "yt_dlp", "librosa", "fontTools"):
        try:
            __import__(m)
            good = True
        except Exception:
            good = False
        line(good, m, "run ./setup.sh")
    line((media.RUNTIME / "models" / "yunet.onnx").exists(), "face model", "run ./setup.sh")
    line((media.ROOT / "graphics" / "remotion" / "node_modules" / "remotion").exists(), "Remotion", "run ./setup.sh")
    line((media.ROOT / "library" / "sfx" / "whoosh-main.ogg").exists(), "recorded sound effects", "library/sounds.json lists every source page; download them into library/sfx")
    line(media.free_gb() > media.CFG["min_free_gb"], f"disk: {media.free_gb():.0f} GB free", "clear projects/*/jobs/*/work")
    print("encoder:", media.video_encoder()[1])
    return 0 if ok else 1


def status() -> None:
    project.PROJECTS.mkdir(exist_ok=True)
    if not any(project.PROJECTS.iterdir()):
        print("no projects yet: kairon new <name>")
    for d in sorted(p for p in project.PROJECTS.iterdir() if p.is_dir()):
        styles = [s.parent.name for s in sorted((d / "styles").glob("*/style.json"))]
        print(f"{d.name}: styles {', '.join(styles) or 'none'}")
        fresh, waiting = project.references(d), [p.name for p in project.media_in(d / "inbox")]
        if fresh:
            print("   not studied yet:", ", ".join(fresh))
        if waiting:
            print("   in the inbox:", ", ".join(waiting))
        for j in sorted(p for p in (d / "jobs").glob("*") if p.is_dir()):
            edits = [f"{p.parent.name}: " + next((k for k in ("final", "preview") if (p.parent / f"{k}.mp4").exists()), "draft")
                     for p in sorted(j.rglob("edit.json"))]
            print(f"   {d.name}/{j.name} |", ", ".join(edits) or ("analysed" if (j / "clips.json").exists() else "empty"))


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="kairon", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, text, *args):
        p = sub.add_parser(name, help=text)
        for a in args:
            p.add_argument(a)
        return p

    add("doctor", "is this PC ready?")
    add("status", "every project: styles, new references, inbox, videos")
    add("sounds", "list the recorded effects and music")
    add("kit", "list the animated scenes")
    add("beats", "tempo, beats, dips and lifts of a song", "file")
    add("new", "start a project", "project")
    add("broll", "index the project's b-roll folder", "project")
    p = add("learn", "learn project/style; with no sources, studies what is new in references/", "style")
    p.add_argument("sources", nargs="*")
    p = add("ingest", "analyse raw clips; with no files, uses the project's inbox", "job")
    p.add_argument("files", nargs="*")
    p.add_argument("--language")
    p = add("draft", "first pass; add --range c01:12.5-40 to make a short", "job")
    p.add_argument("--size", default="9:16", choices=["9:16", "16:9", "1:1", "4:5"])
    p.add_argument("--feel", choices=["natural", "balanced", "fast"], help="breathing room to keep; default from project.yaml")
    p.add_argument("--range", action="append", default=[])
    add("storyboard", "one page to approve before rendering", "job")
    add("preview", "quick low-size render", "job")
    add("render", "full-quality render", "job")
    add("check", "score again", "job").add_argument("--preview", action="store_true")
    for name in ("draft", "storyboard", "preview", "render", "check"):
        sub.choices[name].add_argument("--name", default="long", help="'long', or the name of a short")
        sub.choices[name].add_argument("--style")
    return ap


def main() -> int:
    a, t = parser().parse_args(), time.time()
    if a.cmd == "doctor":
        return doctor()
    if a.cmd == "status":
        status()
        return 0
    if a.cmd == "new":
        print(project.new(a.project))
        return 0
    from . import edl, feel, graphics, ingest, learn, render, score, sound, storyboard
    code = 0
    if a.cmd == "sounds":
        for k in sound.KINDS:
            print(f"{k}: {', '.join(sound.takes(k))}")
        print("music:", "; ".join(f"{m['file']} ({m['feel']})" for m in json.loads((media.ROOT / "library" / "music.json").read_text("utf-8"))))
    elif a.cmd == "kit":
        print(", ".join(sorted(graphics.components())))
    elif a.cmd == "beats":
        print(json.dumps(feel.beats(a.file)))
    elif a.cmd == "learn":
        d, style = project.split(a.style)
        sources = a.sources or project.references(d)
        if not sources:
            raise SystemExit("Nothing new to study. Add links to references/links.txt or videos to references/.")
        learn.learn(d, style, sources)
    elif a.cmd == "broll":
        d, _ = project.split(a.project + "/x")
        found = project.media_in(d / "broll")
        if not found:
            raise SystemExit(f"Put clips and photos in {d / 'broll'} first.")
        ingest.ingest(d / "broll", found, prefix="b")
        print(f"Look at {d / 'broll' / 'analysis'} and describe each one in index.json")
    else:
        job, name, style = project.job(a.job), project.safe(getattr(a, "name", "long")), getattr(a, "style", None)
        home = project.of(job)
        if style and not (home / "styles" / project.safe(style) / "style.json").exists():
            raise SystemExit(f"This project has no style '{style}' yet. Run: learn {home.name}/{style} <links or files>")
        if a.cmd == "ingest":
            given = [Path(x) for x in a.files] or [home / "inbox"]
            files = [f for x in given for f in (project.media_in(x) if x.is_dir() else [x])]
            missing = [str(f) for f in files if not f.exists()]
            if missing or not files:
                raise SystemExit("Not found: " + (", ".join(missing) or f"no videos in {given[0]}"))
            ingest.ingest(job, files, a.language)
            print("Read:", job / "analysis")
        elif a.cmd == "draft":
            ranges = [(x.split(":")[0], *map(float, x.split(":")[1].split("-"))) for x in a.range]
            print(edl.draft(job, name, a.size, ranges, style, a.feel))
        elif a.cmd == "storyboard":
            print(storyboard.build(job, name))
        elif a.cmd in ("preview", "render"):
            if a.cmd == "render":
                score.gate(job, name)
            print(render.render(job, name, a.cmd == "preview"))
            code = 0 if score.report(job, name, style, a.cmd == "preview") else 2
        else:
            code = 0 if score.report(job, name, style, a.preview) else 2
    print(f"({time.time() - t:.0f}s)")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
