"""edit.json -> finished video. Unchanged segments are reused, so a small change is a quick re-render."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from statistics import median

import numpy as np

from . import captions, edl, graphics, media, phrases, project, sound
from .ingest import clip


FINISH = {
    "clean": {"contrast": 1.03, "saturation": 1.04},
    "warm": {"contrast": 1.04, "saturation": 0.96, "temperature": 5900, "curve": "0/0.02 0.25/0.23 0.75/0.78 1/0.98", "glow": 0.1, "vignette": 0.45},
    "film": {"contrast": 1.02, "saturation": 0.88, "curve": "0/0.045 0.3/0.28 0.7/0.73 1/0.95", "glow": 0.14, "grain": 6, "vignette": 0.5},
}


def focus(s: dict, c: dict) -> tuple:
    """Where to point the crop: what the edit says, else the face during this segment, else the centre."""
    f = ([x for x in c.get("faces", []) if s["in"] <= x[0] <= s["out"]]
         or [x for x in c.get("faces", []) if s["in"] - 0.5 <= x[0] <= s["out"] + 0.5] or c.get("faces", []))
    return (s.get("x", median(x[1] for x in f) if f else 0.5), s.get("y", median(x[2] for x in f) + 0.08 if f else 0.5))


def segment(s: dict, c: dict, e: dict, work: Path, preview: bool) -> Path:
    W, H, fps = e["width"], e["height"], e["fps"]
    if preview:
        k = media.CFG["preview_height"] / max(W, H)
        W, H = round(W * k / 2) * 2, round(H * k / 2) * 2
    n = edl.frames(s, fps)
    held = s.get("freeze", 0)
    moving = max(1, n - round(held * fps))
    fx, fy = focus(s, c)
    z0 = s.get("zoom", 1)
    z1, sp = s.get("zoom_to") or z0, s.get("speed", 1)
    grade = {**FINISH.get(e.get("finish"), {}), **(e.get("grade") or {}), **(s.get("grade") or {})}
    paper = e.get("_paper_colour", "#FAF6EC")
    key = hashlib.sha1(json.dumps([c["path"], c["stamp"], s["in"], s["out"], z0, z1, sp, s.get("mute"), s.get("gain_db"),
                                   s.get("fit"), s.get("freeze"), grade, W, H, fps, fx, fy, s.get("frame") and (phrases.CARD_Y, paper, s.get("arrive", True)), s.get("glitch"), 6]).encode()).hexdigest()[:16]
    out = work / f"seg-{key}.mov"
    if out.exists():
        return out
    vf = [media.HDR_TO_SDR] if c.get("hdr") else []
    vf.append(f"setpts=(PTS-STARTPTS)/{sp},fps={fps}")
    if s.get("fit") == "blur":                   # whole picture over a blurred copy: screens and wide shots in 9:16
        vf.append(f"split[p][q];[p]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=24:2,eq=brightness=-0.12[bg];"
                  f"[q]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
    else:
        z = min(z0, z1)
        vf.append(f"scale={round(W * z / 2) * 2}:{round(H * z / 2) * 2}:force_original_aspect_ratio=increase:flags=lanczos,"
                  f"crop={W}:{H}:'clip(iw*{fx}-{W}/2,0,iw-{W})':'clip(ih*{fy}-{H}*0.42,0,ih-{H})'")
        if abs(z1 - z0) > 0.001:                 # slow push or pull; the 2x canvas keeps it smooth
            vf.append(f"scale={W * 2}:{H * 2},zoompan=z='{z0 / z:.5f}+({(z1 - z0) / z:.5f})*min(on/{moving},1)':x='iw/2-iw/zoom/2':"
                      f"y='ih*0.42-ih*0.42/zoom':d=1:s={W}x{H}:fps={fps}")
    if grade:
        vf.append(f"eq=brightness={grade.get('brightness', 0)}:contrast={grade.get('contrast', 1)}:saturation={grade.get('saturation', 1)}")
        if grade.get("greens"):                  # calm a loud green set without touching skin
            vf.append(f"huesaturation=colors=g:saturation={grade['greens']}:strength=1")
        if grade.get("temperature"):
            vf.append(f"colortemperature=temperature={grade['temperature']}:mix=0.8:pl=1")
        if grade.get("curve"):
            vf.append(f"curves=all='{grade['curve']}'")
        if grade.get("glow"):                    # soft light around bright areas
            vf.append(f"format=gbrp,split[g1][g2];[g2]gblur=sigma={W / 40:.1f}[g3];[g1][g3]blend=all_mode=screen:all_opacity={grade['glow']}")
        if grade.get("tint") is not None:        # a colour wash: hue in degrees, 0 is red
            vf.append(f"colorize=hue={grade['tint']}:saturation=0.7:lightness=0.2:mix={grade.get('tint_mix', 0.5)}")
        if grade.get("vignette"):
            vf.append(f"vignette=angle={0.6 * grade['vignette']:.3f}")
        if grade.get("grain"):
            vf.append(f"format=yuv420p,noise=c0s={grade['grain']}:c0f=t")
    if s.get("frame") == "card":                 # the picture shrinks into a small rounded card on paper
        r, u = round(W * 0.07), "(1-pow(1-min(t/0.45,1),4))" if s.get("arrive", True) else "1"
        k = f"(1-{1 - phrases.CARD}*{u})"
        vf.append(f"format=yuv420p[cv];color=c=black:s={W}x{H}:r={fps},format=gray,"
                  f"geq=lum='255*(1-gt(abs(X-{W / 2}),{W / 2 - r})*gt(abs(Y-{H / 2}),{H / 2 - r})*gt(hypot(abs(X-{W / 2})-{W / 2 - r},abs(Y-{H / 2})-{H / 2 - r}),{r}))',"
                  f"trim=end_frame=1,loop=-1:1:0[mk];[cv][mk]alphamerge,scale=w='trunc({W}*{k}/2)*2':h='trunc({H}*{k}/2)*2':eval=frame:flags=bilinear[ca];"
                  f"color=c=0x{paper.lstrip('#')}:s={W}x{H}:r={fps}[bg];"
                  f"[bg][ca]overlay=x='(W-w)/2':y='{H}*(0.5-{0.5 - phrases.CARD_Y}*{u})-h/2':eval=frame:shortest=1")
    if s.get("glitch"):                          # a short digital tear at the start of the shot
        g = s["glitch"]
        vf.append(f"rgbashift=rh={W // 40}:bh=-{W // 40}:gv={H // 160}:enable='lt(t,{g})',noise=alls=34:allf=t:enable='lt(t,{g})'")
    vf.append(f"setsar=1,trim=end_frame={moving},tpad=stop_mode=clone:stop_duration={held + 1},format=yuv420p")
    d = n / fps
    args = ["-v", "error", *(["-loop", 1, "-framerate", fps] if c.get("still") else ["-ss", f"{s['in']:.3f}"]), "-t", f"{s['out'] - s['in'] + 0.2:.3f}", "-i", c["path"]]
    silent = s.get("mute") or not c["has_audio"]
    if silent:
        args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        af = f"atrim=0:{d:.6f}"
    else:
        af = (f"asetpts=PTS-STARTPTS,atempo={sp},volume={s.get('gain_db', 0)}dB,aresample=48000,aformat=channel_layouts=stereo,"
              f"apad,atrim=0:{moving / fps:.6f},afade=t=in:d=0.012,afade=t=out:st={max(0, moving / fps - 0.018):.4f}:d=0.018,"
              f"apad,atrim=0:{d:.6f}")
    tmp = out.with_suffix(".part.mov")
    media.ff(args + ["-filter_complex", f"[0:v:0]{','.join(vf)}[v];[{1 if silent else 0}:a:0]{af}[a]", "-map", "[v]", "-map", "[a]",
                     "-frames:v", n, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24" if preview else "13", "-bf", "0",
                     "-c:a", "pcm_s16le", "-video_track_timescale", "30000", tmp])
    tmp.replace(out)
    return out


def mix(e: dict, lst: Path, total: float, wav: Path, work: Path, covers=()) -> list:
    """Voice levelled; music under it, ducking; recorded effects placed by their peak and levelled against the voice."""
    voice = wav.with_name(wav.stem + "-voice.wav")
    media.ff(["-v", "error", "-f", "concat", "-safe", "0", "-i", lst.name, "-vn", "-af",
              f"highpass=f=75{',afftdn=nr=10:nf=-40' if e.get('denoise') else ''},acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=1.5,"
              f"deesser=i=0.25,aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{total:.4f}", "-c:a", "pcm_s16le", voice.name], cwd=work)
    level = sound.voice_level(sound.samples(voice))
    music, inputs, k, parts = edl.cues(e), ["-i", voice.name], 1, ["[voice]"]
    g = ["[0:a]" + ("asplit=2[voice][key]" if music else "anull[voice]")]
    for j, m in enumerate(music):
        at = m.get("at", 0)
        n = min(m.get("for", total), total - at)
        fi, fo = m.get("fade_in", 0.4), min(m.get("fade_out", 1.4), n)
        f = sound.track(m)
        # `under`: how far the music sits below the voice, whatever volume the file was made at
        gain = level - m["under"] - sound.loud(sound.samples(f)[:sound.SR * 60]) if "under" in m else m.get("gain_db", -14)
        inputs += ["-stream_loop", "-1", "-ss", m.get("from", 0), "-i", f.resolve()]
        g.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{n:.4f},asetpts=PTS-STARTPTS,volume={gain:.2f}dB,"
                 f"equalizer=f=2500:t=q:w=0.8:g=-3,afade=t=in:d={max(fi, 0.005)},afade=t=out:st={n - fo:.3f}:d={max(fo, 0.005)},adelay={round(at * 1000)}:all=1[m{j}]")
        k += 1
    if music:
        g.append(f"{''.join(f'[m{j}]' for j in range(len(music)))}amix=inputs={len(music)}:duration=longest:normalize=0,apad,atrim=0:{total:.4f}[bed];"
                 f"[bed][key]sidechaincompress=threshold=0.04:ratio=5:attack=25:release=420[music]")
        parts.append("[music]")
    placed = sound.place(e.get("sfx", []), level)
    if e.get("room", True):                      # a quiet real room under everything, so no cut lands in dead silence
        r = sound.library()["room-fs-329569-roomtone-bedroom-yew"]
        placed.append((sound.path({"file": r["name"]}), 0.0, level + sound.KINDS["room"][0] - r["db"], f"highpass=f=120,aloop=-1:size=900000,atrim=0:{total:.3f}"))
    for j, (f, at, gain, tone) in enumerate(placed):
        inputs += ["-i", f.resolve()]
        g.append(f"[{k + j}:a]{tone},aresample=48000,aformat=channel_layouts=stereo,volume={gain:.2f}dB,adelay={round(at * 1000)}:all=1[s{j}]")
        parts.append(f"[s{j}]")
    n = k + len(placed)
    for j, (f, at, _, b) in enumerate(x for x in covers if not x[3]["mute"]):       # b-roll that brings its own sound
        inputs += ["-i", f.name]
        g.append(f"[{n + j}:a]adelay={round(at * 1000)}:all=1[b{j}]")
        parts.append(f"[b{j}]")
    g.append(f"{''.join(parts)}amix=inputs={len(parts)}:duration=first:normalize=0[out]")
    media.ff(["-v", "error", *inputs, "-filter_complex", ";".join(g), "-map", "[out]", "-c:a", "pcm_s24le", wav.name], cwd=work)
    return [{"file": f.stem, "at": round(at, 2), "gain_db": round(gain, 1)} for f, at, gain, _ in placed]


def render(job: Path, name: str, preview=False) -> Path:
    e = edl.load(job, name)
    errors, warnings = edl.validate(job, e)
    for w in warnings:
        print("  warning:", w)
    if errors:
        raise SystemExit("The edit has problems, nothing was rendered:\n  " + "\n  ".join(errors))
    if media.free_gb() < media.CFG["min_free_gb"]:
        raise SystemExit(f"Only {media.free_gb():.1f} GB free. Clear old jobs' work folders first.")
    house = project.house(project.of(job))
    e["_paper_colour"] = house["looks"]["paper"]["background"]
    work = job / "work"
    work.mkdir(exist_ok=True)
    tl, cache, files = edl.timeline(e), {}, []
    for i, (s, _, _) in enumerate(tl):
        c = cache.get(s["clip"]) or cache.setdefault(s["clip"], clip(job, s["clip"]))
        files.append(segment(s, c, e, work, preview))
        print(f"  segment {i + 1}/{len(tl)}", flush=True)
    covers = []
    for i, b in enumerate(e.get("broll", [])):
        b = {"mute": True, **b}
        c = cache.get(b["clip"]) or cache.setdefault(b["clip"], clip(job, b["clip"]))
        covers.append((segment(b, c, e, work, preview), round(b["at"] * e["fps"]) / e["fps"], edl.frames(b, e["fps"]) / e["fps"], b))
        print(f"  b-roll {i + 1}/{len(e['broll'])}", flush=True)
    tag = f"{name}-{'preview' if preview else 'final'}"
    lst, wav = work / f"{tag}.txt", work / f"{tag}.wav"
    lst.write_text("".join(f"file '{f.name}'\n" for f in files), "utf-8")
    hold = e.get("tail_hold", 0)
    total = tl[-1][1] + tl[-1][2] + hold
    scenes = sorted(e.get("graphics", []), key=lambda g: g["layout"] == "over")
    drawn = graphics.render(job, e, scenes, work, media.CFG["preview_height"] / max(e["width"], e["height"]) if preview else 1.0)
    if scenes:
        print(f"  {len(scenes)} graphics", flush=True)
    heard = mix(e, lst, total, wav, work, covers)
    target = e.get("loudness", -14)
    m, norm = media.loudness(wav, target), "anull"
    if float(m["input_i"]) > -70:
        norm = (f"loudnorm=I={target}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
                f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    out = edl.edit_dir(job, name) / ("preview.mp4" if preview else "final.mp4")
    tmp = out.with_suffix(".part.mp4")
    W, H = (media.probe(files[0])[k] for k in ("width", "height"))
    halves = [g for g in scenes if g["layout"] == "half"]
    over, last = f"[base]split={len(halves) + 1}[l0]{''.join(f'[f{i}]' for i in range(len(halves)))};", "l0"

    def lay(source, at, length, where="0:0"):
        nonlocal over, last
        new = f"l{over.count('overlay=') + 1}"
        over += f"[{last}]{source}overlay={where}:eof_action=pass:format=auto:enable='between(t,{at - 0.005:.4f},{at + length - 0.012:.4f})'[{new}];"
        last = new

    for i, (_, at, n, _) in enumerate(covers):
        over += f"[{i + 2}:v]setpts=PTS-STARTPTS+{at:.5f}/TB[c{i}];"
        lay(f"[c{i}]", at, n)
    for i, g in enumerate(scenes):
        at, n = round(g["at"] * e["fps"]) / e["fps"], round(g["for"] * e["fps"]) / e["fps"]
        if g["layout"] == "half":                # the scene takes one half, the speaker is re-centred in the other
            s = next((s for s, t, d in tl if t <= g["at"] + g["for"] / 2 < t + d), tl[-1][0])
            c = clip(job, s["clip"])
            x, y = edl.on_screen(s, c, focus(s, c), W, H) or (0.5, 0.4)
            tall, j = H > W, halves.index(g)
            h, w = H // 4 * 2, W // 4 * 2
            over += (f"[f{j}]crop={W}:{H - h}:0:{round(min(max(y * H - H * 0.21, 0), h))}[p{j}];" if tall
                     else f"[f{j}]crop={W - w}:{H}:{round(min(max(x * W - W / 4, 0), w))}:0[p{j}];")
            lay(f"[p{j}]", at, n, f"0:{h}" if tall else f"{w}:0")
        over += f"[{i + 2 + len(covers)}:v]setpts=PTS-STARTPTS+{at:.5f}/TB[g{i}];"
        lay(f"[g{i}]", at, n)
    sources = [x for f in [*(c[0] for c in covers), *drawn] for x in ("-i", f.name)]
    said, screen = [], None
    if (e.get("captions") or {}).get("mode") == "phrases":       # look at the finished picture before placing any words on it
        small = (round(W / H * 480 / 2) * 2, 480) if H > W else (480, round(H / W * 480 / 2) * 2)
        raw = work / f"{tag}.look"
        media.ff(["-v", "error", "-f", "concat", "-safe", "0", "-i", lst.name, "-i", wav.name, *sources, "-filter_complex",
                  f"[0:v]tpad=stop_mode=clone:stop_duration={hold + 0.5}[base];{over}[{last}]fps=5,scale={small[0]}:{small[1]}[v]",
                  "-map", "[v]", "-t", f"{total:.4f}", "-f", "rawvideo", "-pix_fmt", "rgb24", raw.name], cwd=work)
        screen = phrases.Screen(np.fromfile(raw, np.uint8).reshape(-1, small[1], small[0], 3), 5)
        raw.unlink()
    (work / f"{tag}.ass").write_text(captions.build(e, edl.words_on_timeline(job, e), total, house, screen, said), "utf-8-sig")
    (edl.edit_dir(job, name) / "report.json").write_text(json.dumps({"phrases": said, "sounds": heard}, indent=1, ensure_ascii=False), "utf-8")
    fonts = os.path.relpath(graphics.HOME / "public" / "fonts", work).replace("\\", "/")
    media.ff(["-v", "error", "-f", "concat", "-safe", "0", "-i", lst.name, "-i", wav.name,
              *sources, "-filter_complex",
              f"[0:v]tpad=stop_mode=clone:stop_duration={hold + 0.5}[base];{over}[{last}]ass={tag}.ass:fontsdir={fonts}[v];[1:a]{norm},aresample=48000[a]",
              "-map", "[v]", "-map", "[a]", "-frames:v", round(total * e["fps"]), *media.video_encoder(preview),
              "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k",
              "-t", f"{total:.4f}", "-movflags", "+faststart", tmp.resolve()], cwd=work)
    media.slim(tmp)
    tmp.replace(out)
    return out
