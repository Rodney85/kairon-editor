"""Word-timed captions and titles as an ASS file, drawn by FFmpeg."""
from __future__ import annotations

import re


def _t(x: float) -> str:
    cs = max(0, round(x * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _c(h: str) -> str:
    h = h.lstrip("#")
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def _esc(s: str) -> str:
    return s.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def cards(words: list, n: int, max_chars: int, gap: float = 0.55, breaks=()) -> list:
    """Group words into caption cards: never across a pause or the end of a sentence."""
    out, cur = [], []
    for w in words:
        if cur and (any(cur[-1]["s"] < b - 0.04 <= w["s"] for b in breaks) or len(cur) >= n or w["s"] - cur[-1]["e"] > gap or re.search(r"[.?!]$", cur[-1]["w"])
                    or sum(len(x["w"]) + 1 for x in cur) + len(w["w"]) > max_chars):
            out.append(cur)
            cur = []
        cur.append(w)
    return out + ([cur] if cur else [])


def build(e: dict, words: list, total: float, house=None, screen=None, report=None) -> str:
    W, H, c = e["width"], e["height"], e.get("captions") or {}
    size, font = c.get("size", 80), c.get("font", "Arial Black")
    base, side = _c(c.get("color", "#FFFFFF")), round(W * 0.08)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Cap,{font},{size},{base},&H00FFFFFF,&H50101010,&H80000000,0,0,0,0,100,100,-1,0,1,{max(2, size // 18)},{max(1, size // 40)},5,{side},{side},0,1
Style: Small,{font},{size},{base},&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
Style: Title,{font},{round(size * 1.15)},&H00FFFFFF,&H00FFFFFF,&H00101010,&HA0000000,0,0,0,0,100,100,0,0,1,{max(2, size // 12)},{max(1, size // 24)},5,{side},{side},0,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    ev = []
    if c.get("on", True):
        if c.get("show"):                        # only the moments worth weight: [[from, to], ...] in the finished video
            words = [w for w in words if any(a <= (w["s"] + w["e"]) / 2 <= b for a, b in c["show"])]
        hidden = [(g["at"], g["at"] + g["for"]) for g in e.get("graphics", []) if not g.get("captions", g["layout"] == "over" or g["layout"] == "half" and H > W)]
        words = [w for w in words if not any(a <= (w["s"] + w["e"]) / 2 < b for a, b in hidden)]
        if c.get("mode") == "phrases" and house:
            from . import edl, phrases
            paper = [(t, t + d) for s, t, d in edl.timeline(e) if s.get("frame") == "card"]
            ink = [(g["at"], g["at"] + g["for"]) for g in e.get("graphics", []) if g["layout"] == "full" and e.get("look") == "paper"]
            words, whole = phrases.trim(words, c.get("trim", []))
            c = {**c, "breaks": [b for b in c.get("breaks", []) if not any(x + 0.05 < b < y - 0.05 for x, y in whole)] + [x for r in whole for x in r]}
            groups = cards(words, c.get("words", 6), c.get("chars", 34), c.get("gap", 0.6), c.get("breaks", ()))
            walls = sorted({*(x for p in paper for x in p), *(a for a, _ in hidden), *(g["at"] for g in e.get("graphics", []))})
            got, seen = phrases.draw(groups, {**e, "_paper": paper, "_ink": ink,
                                             "_ends": [y for _, y in paper] + [g["at"] + g["for"] for g in e.get("graphics", [])]}, house, screen, total, walls)
            ev += got
            if report is not None:
                report += seen
            words = []
        # rough glyph width, so a card stays on at most two lines
        groups = cards(words, c.get("words", 3), max(8, int(2 * (W - 2 * side) / (size * 0.72))))
        acc = c.get("accent") or {}
        special = {re.sub(r"[^\w']", "", w.lower()) for w in acc.get("words", [])}
        half = [(g["at"], g["at"] + g["for"]) for g in e.get("graphics", []) if g["layout"] == "half"]
        for g, card in enumerate(groups):
            middle = any(a <= card[0]["s"] < b for a, b in half)       # between the scene above and the face below
            pos = f"{{\\an5\\pos({W // 2},{round(H * (0.5 if middle else c.get('y', 0.7)))})\\blur{max(1, size // 30)}}}"
            limit = groups[g + 1][0]["s"] if g + 1 < len(groups) else total
            end = min([card[-1]["e"] + 0.25, limit, *(a for a, _ in hidden if a >= card[-1]["s"])])
            for k in range(len(card)):
                a, b = card[k]["s"], card[k + 1]["s"] if k + 1 < len(card) else end
                if b - a < 0.01:
                    continue
                parts = []
                for i, x in enumerate(card):
                    t = _esc(x["w"].upper() if c.get("upper") else x["w"])
                    look = f"\\c{base}&"
                    if re.sub(r"[^\w']", "", x["w"].lower()) in special:
                        look = f"\\fn{acc.get('font', font)}\\i1\\fs{round(size * 1.18)}\\c{_c(acc.get('color', '#FFD400'))}&"
                    elif i == k and c.get("highlight"):
                        look = f"\\c{_c(c['highlight'])}&"
                    if c.get("reveal"):
                        look += "\\alpha&HFF&" + ("\\t(0,110,\\alpha&H00&)" if i == k else "") if i >= k else ""
                    parts.append(f"{{{look}}}{t}{{\\r}}{pos}")
                pop = "" if c.get("reveal") or k else "{\\fscx88\\fscy88\\t(0,90,\\fscx100\\fscy100)}"
                ev.append(f"Dialogue: 1,{_t(a)},{_t(b)},Cap,,0,0,0,,{pos}{pop}{' '.join(parts)}")
    face = house["fonts"]["main"] if house else font
    for t in e.get("titles", []):
        ev.append(f"Dialogue: 4,{_t(t['at'])},{_t(t['at'] + t.get('for', 2.5))},Title,,0,0,0,,{{\\an5\\pos({W // 2},{round(H * t.get('y', 0.22))})"
                  f"\\fn{face}\\fs{t.get('size', round(size * 1.15))}\\bord2\\blur1\\fad(200,160)}}{_esc(t['text'])}")
    return head + "\n".join(ev) + "\n"
