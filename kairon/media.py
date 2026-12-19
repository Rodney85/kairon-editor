"""The only file that calls FFmpeg."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
RUNTIME = ROOT / ".runtime"
(RUNTIME / "tmp").mkdir(parents=True, exist_ok=True)
os.environ["HF_HOME"] = str(RUNTIME / "models")
os.environ["TMP"] = os.environ["TEMP"] = str(RUNTIME / "tmp")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".mts"}


class MediaError(RuntimeError):
    pass


def ff(args: list, cwd=None) -> str:
    """Run ffmpeg. Returns its log; raises with the useful last lines on failure."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *map(str, args)], cwd=cwd,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise MediaError("ffmpeg failed:\n" + "\n".join(r.stderr.strip().splitlines()[-8:]))
    return r.stderr


def pcm(path, rate: int) -> bytes:
    """Mono 16-bit samples. `first_pts=0` keeps them aligned with the picture when the sound starts late."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-ac", "1", "-af", f"aresample={rate}:async=1:first_pts=0",
                        "-f", "s16le", "-"], capture_output=True)
    if r.returncode:
        raise MediaError(f"cannot read the sound of {path}: {r.stderr.decode(errors='replace')[-300:]}")
    return r.stdout


def _rate(s: str) -> float:
    a, _, b = (s or "0/1").partition("/")
    return float(a) / float(b or 1) if float(b or 1) else 0.0


def probe(path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise MediaError(f"cannot read {path}: {r.stderr.strip()[-300:]}")
    d = json.loads(r.stdout)
    still = Path(path).suffix.lower() in IMAGE_EXT
    v = next((s for s in d["streams"] if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    out = {"duration": float(d["format"].get("duration") or 0), "has_audio": a is not None, "has_video": v is not None}
    if a:
        out["audio_duration"] = float(a.get("duration") or out["duration"])
    if v:
        rot = next((int(float(s["rotation"])) for s in v.get("side_data_list", []) if "rotation" in s), 0)
        w, h = v["width"], v["height"]
        if abs(rot) % 180 == 90:
            w, h = h, w
        avg, real = _rate(v.get("avg_frame_rate")), _rate(v.get("r_frame_rate"))
        out |= {"width": w, "height": h, "fps": round(avg or real, 3), "rotation": rot,
                "variable_fps": bool(avg and real and abs(avg - real) / real > 0.01),
                "hdr": v.get("color_transfer") in ("smpte2084", "arib-std-b67"),
                "video_duration": float(v.get("duration") or out["duration"])}
    if still:                                    # a photo lasts as long as you need it to
        out |= {"still": True, "duration": 3600.0, "fps": 30, "variable_fps": False, "has_audio": False}
    return out


HDR_TO_SDR = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
              "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")


@lru_cache
def video_encoder(preview: bool = False) -> tuple:
    if preview:
        return ("-c:v", "libx264", "-preset", "ultrafast", "-crf", "26", "-pix_fmt", "yuv420p")
    if CFG["encoder"] in ("auto", "h264_qsv"):
        try:
            ff(["-v", "error", "-f", "lavfi", "-i", "color=s=640x360:d=0.2", "-pix_fmt", "nv12",
                "-c:v", "h264_qsv", "-f", "null", "-"])
            return ("-c:v", "h264_qsv", "-preset", "slower", "-global_quality", "20", "-pix_fmt", "nv12")
        except MediaError:
            pass
    return ("-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p")


def slim(path: Path, max_mbps=14) -> None:
    """Grain can make a file enormous for no visible gain. Apps recompress anyway, so cap it."""
    if path.stat().st_size * 8 / probe(path)["duration"] / 1e6 <= max_mbps:
        return
    tmp = path.with_suffix(".slim.mp4")
    ff(["-v", "error", "-i", path, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "12M", "-bufsize", "24M",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "copy", "-movflags", "+faststart", tmp])
    tmp.replace(path)


def silences(path, min_len=0.25) -> list:
    # "silent" is relative to how loud this recording is, so quiet microphones are not read as silence
    noise_db = min(-30.0, max(-60.0, float(loudness(path)["input_i"]) - 18))
    log = ff(["-i", path, "-vn", "-af", f"silencedetect=noise={noise_db}dB:d={min_len}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", log)]
    if len(ends) < len(starts):
        ends.append(probe(path)["duration"])
    return [[round(max(0, s), 3), round(e, 3)] for s, e in zip(starts, ends)]


def loudness(path, target=-14) -> dict:
    """Measured loudness, in the form loudnorm wants back for its second pass."""
    log = ff(["-i", path, "-vn", "-af", f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    return json.loads(log[log.rindex("{"):log.rindex("}") + 1])


def black_spans(path) -> list:
    log = ff(["-i", path, "-an", "-vf", "scale=320:-2,blackdetect=d=0.06:pix_th=0.03", "-f", "null", "-"])
    return [[float(a), float(b)] for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]


def contact_sheet(path, out, every=2.0, cols=6, width=240, max_frames=48):
    dur = probe(path)["duration"]
    every = max(every, dur / max_frames)
    rows = max(1, -(-int(dur / every + 1) // cols))
    stamp = ("drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='%{pts\\:hms}':x=6:y=6:fontsize=20:"
             "fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4")
    ff(["-v", "error", "-i", path, "-an", "-vf",
        f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{every:.3f})',scale={width}:-2,{stamp},tile={cols}x{rows}",
        "-frames:v", "1", "-fps_mode", "passthrough", "-q:v", "4", out])


def free_gb() -> float:
    return shutil.disk_usage(ROOT).free / 1e9
