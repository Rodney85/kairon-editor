"""Animated phrases: one big word, the rest small around it, each moving in as it is said.

Placement and backing are decided by looking at the real picture behind every phrase. Rules: references/captions.md.
"""
from __future__ import annotations

import re
from itertools import combinations

import cv2
import numpy as np

from . import media, type as ty

SPOTS = (0.66, 0.62, 0.58, 0.70, 0.54, 0.74, 0.24, 0.18)      # centre of the block, best first
TOP, BOTTOM = 0.07, 0.81                                      # the apps' own buttons live outside this
CARD, CARD_Y = 0.5, 0.46                                      # the paper scene: size of the picture and its centre


def key(w: str) -> str:
    return re.sub(r"[^\w']", "", w.lower())


def is_number(w: str) -> bool:
    return bool(re.search(r"\d", w))


def ease(u: float) -> float:
    return 1 - (1 - min(max(u, 0.0), 1.0)) ** 4


def rgb(h: str) -> str:
    h = h.lstrip("#")
    return f"&H{h[4:6]}{h[2:4]}{h[:2]}&".upper()


def stamp(x: float) -> str:
    cs = max(0, round(x * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def safe(s: str) -> str:
    return s.replace("\\", "/").replace("{", "(").replace("}", ")")


class Screen:
    """A small copy of the finished picture, without words, to look at before placing any."""

    def __init__(self, frames: np.ndarray, fps: float):
        self.f, self.fps, self.seen = frames, fps, {}
        self.det = None

    def during(self, a: float, b: float) -> np.ndarray:
        i = min(int(a * self.fps), len(self.f) - 1)
        return self.f[i:max(i + 1, min(len(self.f), int(np.ceil(b * self.fps))))]

    def faces(self, a: float, b: float) -> list:
        """[(x0, y0, x1, y1)] as fractions, over the whole phrase."""
        out, clip = [], self.during(a, b)
        i0 = min(int(a * self.fps), len(self.f) - 1)
        for k in range(0, len(clip), max(1, len(clip) // 3)):
            if i0 + k not in self.seen:
                h, w = clip[k].shape[:2]
                if self.det is None:
                    self.det = cv2.FaceDetectorYN.create(str(media.RUNTIME / "models" / "yunet.onnx"), "", (w, h), 0.7)
                found = self.det.detect(cv2.cvtColor(clip[k], cv2.COLOR_RGB2BGR))[1]
                self.seen[i0 + k] = [(f[0] / w, f[1] / h, (f[0] + f[2]) / w, (f[1] + f[3]) / h) for f in (found if found is not None else [])]
            out += self.seen[i0 + k]
        return out

    def patch(self, a, b, box) -> np.ndarray:
        c = self.during(a, b)
        h, w = c.shape[1:3]
        x0, y0, x1, y1 = box
        return c[:, max(0, int(y0 * h)):max(1, int(np.ceil(y1 * h))), max(0, int(x0 * w)):max(1, int(np.ceil(x1 * w)))].astype(np.float32) / 255


def luminance(p: np.ndarray) -> np.ndarray:
    lin = np.where(p <= 0.04045, p / 12.92, ((p + 0.055) / 1.055) ** 2.4)
    return lin @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def contrast(white_over: float) -> float:
    return 1.05 / (white_over + 0.05)


def backing(patch: np.ndarray, want: float, most: float) -> tuple:
    """How dark the backing must be for white words to reach `want` contrast here, and the contrast that gives."""
    bright = float(np.percentile(luminance(patch), 90))
    v = 12.92 * bright if bright <= 0.0031308 else 1.055 * bright ** (1 / 2.4) - 0.055
    t = 1.05 / want - 0.05
    need = 1.055 * t ** (1 / 2.4) - 0.055
    a = min(max(1 - need / max(v, 1e-3), 0.18), most)
    got = v * (1 - a)
    return a, contrast(((got + 0.055) / 1.055) ** 2.4 if got > 0.04045 else got / 12.92)


def wrap(words: list, font: str, em: float, limit: float) -> list:
    """As few lines as fit, with the words shared so that no line is left with a stray word."""
    space, n = ty.width(font, em, " ") * 1.1, len(words)
    lengths = [ty.width(font, em, w["w"]) for w in words]
    line = lambda a, b: sum(lengths[a:b]) + space * (b - a - 1)
    for rows in range(1, n + 1):
        ways = [(0, *cut, n) for cut in combinations(range(1, n), rows - 1)]
        best = min(ways, key=lambda w: max(line(a, b) for a, b in zip(w, w[1:])))
        if max(line(a, b) for a, b in zip(best, best[1:])) <= limit or rows == n:
            return [words[a:b] for a, b in zip(best, best[1:])]
    return []


def layout(card: list, h: int, T: dict, fonts: dict, W: int) -> dict:
    """Every word's size and place, relative to the block's centre line (the big word's baseline is y = 0)."""
    k = W / 1080 if W <= 1080 else W / 1920 * 1.15
    small, limit = T["small"] * k, W * 0.8
    word = re.sub(r"[.,!?;:]+$", "", card[h]["w"])
    number = is_number(word)
    font, em = (fonts["strong"], T["number"] * k) if number else (fonts["accent"], T["hero"] * k)
    name = h > 0 and word[:1].isupper() and card[h - 1]["w"][-1] not in ".?!"          # a capital inside a sentence is a name: keep it
    word = word if number or name else word.lower()
    em *= min(1.0, limit / ty.width(font, em, word))
    out, space, lead = [], ty.width(fonts["main"], small, " ") * 1.1, small * 1.22

    def line(ws, baseline):
        x = -(sum(ty.width(fonts["main"], small, w["w"]) for w in ws) + space * (len(ws) - 1)) / 2
        for w in ws:
            n = ty.width(fonts["main"], small, w["w"])
            out.append({"text": w["w"], "font": fonts["main"], "em": small, "x": x + n / 2, "y": baseline, "s": w["s"], "w": n, "big": False})
            x += n + space

    above, below = wrap(card[:h], fonts["main"], small, limit), wrap(card[h + 1:], fonts["main"], small, limit)
    top = -ty.x_height(font, em) * (1.42 if number else 1.5) - small * 0.28
    for i, ws in enumerate(reversed(above)):
        line(ws, top - i * lead)
    out.append({"text": word, "font": font, "em": em, "x": 0.0, "y": 0.0, "s": card[h]["s"], "w": ty.width(font, em, word), "big": True, "number": number})
    under = small * (1.28 if number else 1.42)
    for i, ws in enumerate(below):
        line(ws, under + i * lead)
    up = min(w["y"] - ty.x_height(w["font"], w["em"]) * 1.45 for w in out)
    down = max(w["y"] + w["em"] * 0.24 for w in out)
    return {"words": out, "up": up, "down": down, "width": max(abs(w["x"]) + w["w"] / 2 for w in out) * 2}


def choose(screen: Screen, box: dict, a: float, b: float, W: int, H: int, wanted, last, spec) -> dict:
    """The calmest allowed place: never on a face, inside the safe area, and not jumping about between phrases."""
    faces, best = screen.faces(a, b), None
    tall, half = (box["down"] - box["up"]) / H, box["width"] / W / 2
    for i, y in enumerate([wanted] if wanted is not None else SPOTS):
        top, bottom = y - tall / 2, y + tall / 2
        if wanted is None and (top < TOP or bottom > BOTTOM):
            continue
        rect = (max(0, 0.5 - half - 0.02), top - 0.01, min(1, 0.5 + half + 0.02), bottom + 0.01)
        hit = max([max(0, min(rect[2], f[2]) - max(rect[0], f[0])) * max(0, min(rect[3], f[3]) - max(rect[1], f[1])) / max(1e-6, (f[2] - f[0]) * (f[3] - f[1]))
                   for f in faces] or [0.0])
        p = screen.patch(a, b, rect)
        light = luminance(p)
        busy = float(np.abs(np.diff(light, axis=2)).mean() + np.abs(np.diff(light, axis=1)).mean())
        cost = (50 * hit if hit > 0.02 else 0) + float(light.mean()) * 1.2 + busy * 6 + i * 0.07 + (abs(y - last) * 1.6 if last is not None else 0)
        if best is None or cost < best["cost"]:
            alpha, got = backing(p, spec["contrast"], spec["most"])
            best = {"cost": cost, "y": y, "face": hit, "alpha": alpha, "contrast": got}
    return best or {"cost": 0, "y": 0.66, "face": 0.0, "alpha": spec["most"], "contrast": 0.0}


def oval(w: float, h: float) -> str:
    k, rx, ry = 0.5523, w / 2, h / 2
    f = lambda *v: " ".join(str(round(n)) for n in v)
    return (f"m {f(rx, 0)} b {f(rx + k * rx, 0, w, ry - k * ry, w, ry)} {f(w, ry + k * ry, rx + k * rx, h, rx, h)} "
            f"{f(rx - k * rx, h, 0, ry + k * ry, 0, ry)} {f(0, ry - k * ry, rx - k * rx, 0, rx, 0)}")


def trim(words: list, cuts: list) -> tuple:
    """Fast talk shortened on screen. Only words really said, in the order they were said: (words, breaks to ignore)."""
    for a, b, text in cuts:
        inside, want, kept = [w for w in words if a - 0.02 <= w["s"] < b - 0.02], [key(x) for x in text.split()], []
        for w in reversed(inside):
            if want and key(w["w"]) == want[-1]:
                want.pop()
                kept.append(w)
        if want:
            raise SystemExit(f"captions.trim at {a:.2f}s uses words that were not said there: {' '.join(want)} (from '{text}')")
        first = kept[-1] if kept else None             # a dropped "somebody," or "you see," must not cost reading time
        words = [{**w, "s": inside[0]["s"]} if w is first and w["s"] - inside[0]["s"] < 0.6 else w for w in words if w not in inside or w in kept]
    return words, [(a, b) for a, b, _ in cuts]


def letters(card: list) -> int:
    return sum(len(w["w"]) + 1 for w in card) - 1


def settle(groups: list, total: float, barriers: list, read: dict, ends=()) -> list:
    """[(card, from, to)]: every phrase stays until it can be read; one that cannot is joined to its neighbour."""
    def times(gs):
        out = []
        for i, c in enumerate(gs):
            stop = min([gs[i + 1][0]["s"] if i + 1 < len(gs) else total, *(t for t in barriers if t > c[-1]["s"] + 0.05)])
            out.append((c, c[0]["s"], min(stop, max(c[-1]["e"] + read["linger"], c[0]["s"] + letters(c) / read["speed"]))))
        return out

    def short(x):                                  # seconds missing before this phrase can be read
        return max(read["least"], letters(x[0]) / read["join"]) - (x[2] - x[1])

    gs, stuck = [list(g) for g in groups], set()
    for g in gs:                                   # said just before a scene ends: wait for the cut, never straddle it
        late = next((t for t in ends if g[0]["s"] < t - 0.01 and t - g[0]["s"] < 0.5), None)
        if late:
            g[0] = {**g[0], "s": late}
    while True:
        now = times(gs)
        bad = [(short(x), i) for i, x in enumerate(now) if short(x) > 0.02 and x[0][0]["s"] not in stuck]
        if not bad:
            for k in range(len(now) - 1):          # still brief: the next phrase waits a moment, if it has time to spare
                (c, a, b), (d, a2, b2) = now[k], now[k + 1]
                if a2 - b < 0.02 and not any(abs(t - b) < 0.05 for t in barriers):
                    give = min(short(now[k]), 0.45, -short(now[k + 1]))
                    if give > 0:
                        now[k], now[k + 1] = (c, a, b + give), (d, a2 + give, b2)
            return now
        _, i = max(bad)
        best = None
        for j in (i - 1, i):                       # join with the one before, or the one after
            if j < 0 or j + 1 >= len(gs) or len(gs[j]) + len(gs[j + 1]) > read["words"] or any(gs[j][0]["s"] < t <= gs[j + 1][0]["s"] + 0.02 for t in barriers) \
                    or gs[j][-1]["w"][-1] in ".?!" or gs[j + 1][0]["s"] - gs[j][-1]["e"] > 1:      # a sentence or a long pause always parts them
                continue
            trial = gs[:j] + [gs[j] + gs[j + 1]] + gs[j + 2:]
            left = max(0, short(times(trial)[j]))
            if left < max(0, short(now[j])) + max(0, short(now[j + 1])) - 0.02:
                cost = left + 0.02 * len(trial[j])
                best = min(best or (9e9, None), (cost, j))
        if best is None:
            stuck.add(gs[i][0]["s"])
        else:
            j = best[1]
            gs[j:j + 2] = [gs[j] + gs[j + 1]]


def draw(groups: list, e: dict, house: dict, screen: Screen, total: float, barriers: list) -> tuple:
    """(subtitle events, a report of every phrase for the checks). `barriers`: times no phrase may cross."""
    W, H, fps, c = e["width"], e["height"], e["fps"], e.get("captions") or {}
    T, M, fonts, spec = house["text"], house["motion"], house["fonts"], house["backing"]
    picks = {key(w) for w in c.get("hero", [])}
    paper = [(x[0], x[1]) for x in e.get("_paper", [])]
    look = house["looks"]["paper"]
    events, report, last = [], [], None
    f = 1 / fps
    say = lambda layer, a, b, tags, text: events.append(f"Dialogue: {layer},{stamp(a)},{stamp(b)},Small,,0,0,0,,{{{tags}}}{text}")
    for card, a, b in settle(groups, total, barriers, house["reading"], e.get("_ends", [])):
        a, b = round(a * fps) / fps, round(b * fps) / fps
        if b - a < 3 * f:
            continue
        h = next((i for i, w in enumerate(card) if key(w["w"]) in picks), None)
        if h is None:
            h = next((i for i, w in enumerate(card) if is_number(w["w"])), None)
        if h is None:
            h = max(range(len(card)), key=lambda i: len(key(card[i]["w"])))
        box = layout(card, h, T, fonts, W)
        on_paper = any(x <= a + 0.02 < y for x, y in paper)
        on_ink = on_paper or any(x <= a + 0.02 < y for x, y in e.get("_ink", []))     # words on a paper scene are printed, not backed
        wanted = next((y for x0, x1, y in c.get("place", []) if x0 <= a < x1), None)
        if on_paper:                                  # above the picture, all together, in ink
            base = (CARD_Y - CARD / 2) * H - box["down"] - 0.018 * H
            spot = {"y": (base + (box["up"] + box["down"]) / 2) / H, "face": 0.0, "alpha": 0.0, "contrast": 15.0}
        else:
            spot = choose(screen, box, a, b, W, H, wanted, last, spec)
            last = spot["y"]
            base = spot["y"] * H - (box["up"] + box["down"]) / 2
            pw, ph = min(W * 1.15, box["width"] + 0.34 * W), (box["down"] - box["up"]) + 0.13 * H
            cy = spot["y"] * H
            if on_ink:
                spot |= {"alpha": 0.0, "contrast": 15.0}
            else:
                say(0, a, b, f"\\an7\\pos({round(W / 2 - pw / 2)},{round(cy - ph / 2)})\\fad(160,{round(M['leave'] * 1000)})\\c&H000000&\\bord0\\shad0"
                             f"\\1a&H{round(255 * (1 - spot['alpha'])):02X}&\\blur90\\p1", oval(pw, ph) + "{\\p0}")
        ink, edge = (look["ink"], None) if on_ink else (c.get("color", "#FFFFFF"), "#101010")
        out_n = max(2, round(M["leave"] * fps))
        out_at = b - out_n * f
        order = sorted(w["s"] for w in box["words"])
        step = min(0.06, house["reading"]["arrive"] / max(1, len(order) - 1))
        for w in box["words"]:
            x, y, size = W / 2 + w["x"], ty.centre(w["font"], w["em"], base + w["y"]), ty.ass_size(w["font"], w["em"])
            start = min(max(a, round((a + order.index(w["s"]) * step) * fps) / fps), out_at - f)     # the phrase is whole almost at once, not word by word
            n = max(1, round((M["wipe"] if w["big"] and not w.get("number") else M["rise"]) * fps))
            n = min(n, max(1, round((out_at - start) * fps)))
            text, look_tags = safe(w["text"]), f"\\an5\\fn{w['font']}\\c{rgb(ink)}"
            rim = "\\bord0\\shad0" if edge is None else f"\\bord{2.4 if w['big'] else 2.8}\\3c{rgb(edge)}\\3a&H30&\\shad0"

            def show(t0, t1, dy=0.0, alpha=0, scale=100.0, clip=""):
                al = f"\\1a&H{alpha:02X}&" + ("" if edge is None else f"\\3a&H{max(alpha, 0x30):02X}&")
                tail = f"\\pos({x:.1f},{y + dy:.1f})\\fs{size}\\fscx{scale:.1f}\\fscy{scale:.1f}{clip}"
                if edge is not None:                   # a tight soft shadow under the letters, on top of the wide backing
                    say(1, t0, t1, f"{look_tags}\\c&H000000&\\bord3\\3c&H000000&\\shad0\\blur9\\1a&H{max(alpha, 0x50):02X}&\\3a&H{max(alpha, 0x50):02X}&" + tail, text)
                say(3 if w["big"] else 2, t0, t1, look_tags + rim + al + "\\blur0.4" + tail, text)

            for i in range(n):                        # arriving, frame by frame, so the easing is exact
                u = ease((i + 1) / n)
                t0, t1 = start + i * f, start + (i + 1) * f
                if w["big"] and not w.get("number"):  # written on from left to right
                    edge_x = x - w["w"] / 2 - 0.06 * w["em"] + (w["w"] + 0.3 * w["em"]) * u
                    show(t0, t1, dy=(1 - u) * w["em"] * 0.05, clip=f"\\clip(0,0,{round(edge_x)},{H})")
                elif w["big"]:
                    show(t0, t1, alpha=round(255 * (1 - min(1, 2.2 * (i + 1) / n))), scale=118 - 18 * u)
                else:
                    show(t0, t1, dy=(1 - u) * w["em"] * 0.42, alpha=round(255 * (1 - min(1, 2 * (i + 1) / n))))
            show(start + n * f, out_at)
            for i in range(out_n):                    # leaving together, upwards
                u = ((i + 1) / out_n) ** 2
                show(out_at + i * f, out_at + (i + 1) * f, dy=-u * 0.012 * H, alpha=min(255, round(255 * u)))
        read = float(b - out_n * f - a)
        report.append({"at": round(a, 2), "for": round(b - a, 2), "text": " ".join(w["w"] for w in card), "big": card[h]["w"], "y": round(spot["y"], 3),
                       "face": round(spot["face"], 3), "contrast": round(spot["contrast"], 1), "backing": round(spot["alpha"], 2),
                       "letters_per_second": round(letters(card) / read, 1), "smallest": round(min(w["em"] for w in box["words"])),
                       "whole_for": round(read - (len(order) - 1) * step, 2)})
        report[-1] = {k: v if isinstance(v, (str, int)) else float(v) for k, v in report[-1].items()}
    return events, report
