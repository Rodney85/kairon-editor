"""One folder per project: who it is for, its references, styles, footage and videos. Projects never mix."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from .media import IMAGE_EXT, ROOT, VIDEO_EXT

PROJECTS = ROOT / "projects"
FOLDERS = ("references", "styles", "assets/fonts", "assets/music", "broll", "inbox", "jobs")
BLANK = """# Anything blank is unknown: ask, do not guess.
name: {name}
who: ""
audience: ""
feel: balanced            # natural | balanced | fast
style: ""                 # default style, from styles/
# Branding: leave these out to use house.yaml, the shared look. Add them when the project has its own.
# fonts: {{main: ..., strong: ..., accent: ...}}
# looks: {{paper: {{ink: ..., background: ..., accent: ...}}, dark: {{...}}}}
# look: paper               # dark | paper
# finish: clean             # clean | warm | film
music: ""                 # what it should feel like
call_to_action: ""        # none | soft | direct
never: []
"""


def safe(name: str) -> str:
    if not name or any(c in name for c in '\\/:*?"<>|') or name.startswith("."):
        raise SystemExit(f"'{name}' is not a usable name. Use something simple, like week-51")
    return name


def split(ref: str) -> tuple:
    """'personal/week-51' -> (project folder, 'week-51')"""
    p, _, v = ref.partition("/")
    if not v:
        raise SystemExit(f"Write it as project/{p}, for example personal/{p}")
    d = PROJECTS / safe(p)
    if not d.is_dir():
        have = ", ".join(x.name for x in PROJECTS.iterdir() if x.is_dir()) if PROJECTS.exists() else "none"
        raise SystemExit(f"There is no project '{p}'. Projects: {have}. Make one with: new {p}")
    return d, safe(v)


def job(ref: str) -> Path:
    d, v = split(ref)
    return d / "jobs" / v


def of(job_dir: Path) -> Path:
    """The project a job folder belongs to."""
    return job_dir.parents[1]


def settings(project_dir: Path) -> dict:
    p = project_dir / "project.yaml"
    return (yaml.safe_load(p.read_text("utf-8")) or {}) if p.exists() else {}


def house(project_dir: Path) -> dict:
    """The house look with this project's own branding laid over it."""
    h = yaml.safe_load((ROOT / "house.yaml").read_text("utf-8"))
    for k, v in settings(project_dir).items():
        if k in h and v not in (None, "", {}):
            h[k] = {**h[k], **v} if isinstance(h[k], dict) else v
    return h


def new(name: str) -> Path:
    d = PROJECTS / safe(name)
    for f in FOLDERS:
        (d / f).mkdir(parents=True, exist_ok=True)
    for f, text in (("project.yaml", BLANK.format(name=name)), ("taste.md", "# Taste: what was liked and rejected\n\nOne line each, with the date.\n"),
                    ("references/links.txt", "# One link per line. Videos can also be dropped in this folder.\n")):
        if not (d / f).exists():
            (d / f).write_text(text, "utf-8")
    return d


def references(project_dir: Path) -> list:
    """References nobody has studied yet."""
    known = {e["source"] for s in (project_dir / "styles").glob("*/style.json") for e in json.loads(s.read_text("utf-8"))["examples"]}
    r = project_dir / "references"
    links = [x.strip() for x in (r / "links.txt").read_text("utf-8").splitlines()] if (r / "links.txt").exists() else []
    found = [x for x in links if x and not x.startswith("#")] + [str(p) for p in sorted(r.glob("*")) if p.suffix.lower() in VIDEO_EXT]
    return [x for x in found if x not in known]


def media_in(folder: Path) -> list:
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in VIDEO_EXT | IMAGE_EXT and "analysis" not in p.parts)
