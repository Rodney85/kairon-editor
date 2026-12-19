"""Words with timing, fillers, and repeated takes."""
from __future__ import annotations

import re
from functools import lru_cache

import numpy as np

from ..media import CFG, pcm

FILLERS = {"um", "uh", "umm", "uhh", "uhm", "erm", "er", "hmm", "mmm", "mm", "ah"}


@lru_cache
def _model():
    from faster_whisper import WhisperModel
    return WhisperModel(CFG["whisper_model"], device="cpu", compute_type="int8", cpu_threads=4)


def transcribe(path, language=None) -> dict:
    # The prompt contains hesitations so Whisper keeps them instead of tidying the speech up.
    segs, info = _model().transcribe(np.frombuffer(pcm(path, 16000), np.int16).astype(np.float32) / 32768, language=language, word_timestamps=True, vad_filter=True, beam_size=3,
                                     condition_on_previous_text=False,
                                     initial_prompt="Umm, so, uh, like, I was... I was, er, thinking.")
    words = [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 2)}
             for s in segs for w in (s.words or []) if w.word.strip()]
    words = join_numbers(words)
    for a, b in zip(words, words[1:]):           # no overlaps: they would double words at a cut
        a["e"] = min(a["e"], max(b["s"], a["s"] + 0.02))
    return {"language": info.language, "words": words}


def join_numbers(words: list) -> list:
    """Whisper writes "100 ,000" and "96 %": one spoken word each."""
    out = []
    for w in words:
        if out and re.fullmatch(r"[,.]\d+[.,]?|%[.,]?|-\w+[.,]?", w["w"]):
            out[-1] = {**out[-1], "w": out[-1]["w"] + w["w"], "e": w["e"]}
        else:
            out.append(w)
    return out


def snap(words: list, silences: list) -> list:
    """Whisper stretches words into neighbouring silence. Pull their edges back to where the sound really is."""
    for w in words:
        for a, b in silences:
            if a <= w["s"] < b < w["e"] - 0.05:              # starts in silence
                w["s"] = b
            elif w["s"] <= a and b < w["e"]:                 # a pause inside one word: keep the longer side
                w["s"], w["e"] = (b, w["e"]) if w["e"] - b > a - w["s"] else (w["s"], a)
            elif w["s"] + 0.05 < a < w["e"] <= b + 0.25:     # runs on into silence
                w["e"] = a
    return words


def norm(w: str) -> str:
    return re.sub(r"[^\w']", "", w.lower())


def phrases(words: list, gap: float) -> list:
    """Index ranges [i, j) of words said without a pause longer than `gap`."""
    out, i = [], 0
    for k in range(1, len(words) + 1):
        if k == len(words) or words[k]["s"] - words[k - 1]["e"] > gap:
            out.append((i, k))
            i = k
    return out


def retakes(words: list, n=4, window=25.0) -> list:
    """A phrase whose opening words are said again soon after is a likely false start: keep the last one.
    Returns [(i, j, text)] word ranges to drop. These are suggestions; repetition can be deliberate."""
    toks = [norm(w["w"]) for w in words]
    drops, i = [], 0
    while i <= len(words) - 2 * n:
        hit = None
        starts = i == 0 or words[i]["s"] - words[i - 1]["e"] > 0.15 or re.search(r"[.?!]$", words[i - 1]["w"])
        if starts:
            for j in range(i + n, len(words) - n + 1):
                if words[j]["s"] - words[i]["s"] > window:
                    break
                if toks[j:j + n] == toks[i:i + n]:
                    hit = j
        if hit:
            drops.append((i, hit, " ".join(w["w"] for w in words[i:hit])))
            i = hit
        else:
            i += 1
    return drops
