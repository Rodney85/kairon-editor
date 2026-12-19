#!/usr/bin/env bash
# Prepares this PC for Kairon-Editor. Run once, in Git Bash, from this folder: ./setup.sh   (safe to run again)
set -euo pipefail
cd "$(dirname "$0")"
for t in ffmpeg ffprobe node npm curl; do command -v "$t" >/dev/null || { echo "Please install $t, open a new terminal, and run this again. See README.md."; exit 1; }; done
py=.runtime/venv/Scripts/python.exe
if [ ! -x "$py" ]; then
  echo "Python tools..."
  py -3.12 -m venv .runtime/venv 2>/dev/null || python -m venv .runtime/venv
fi
"$py" -m pip install --quiet --disable-pip-version-check -r requirements.lock.txt
mkdir -p .runtime/models library/music projects
face=.runtime/models/yunet.onnx
if [ ! -f "$face" ]; then
  echo "Face finder..."
  curl -fsSL -o "$face.part" https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
  echo "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4  $face.part" | sha256sum -c --quiet && mv "$face.part" "$face"
fi
echo "Animated scenes..."
[ -d graphics/remotion/node_modules/remotion ] || (cd graphics/remotion && npm ci --no-audit --no-fund)
echo "Music (free licence, straight from Mixkit)..."
for m in cyberpunk-city:140 other-world:723 pilates-and-yoga:419 hazy-after-hours:132 jungle-voices:517 its-love:834; do
  f="library/music/${m%%:*}.mp3"; n="${m##*:}"
  [ -f "$f" ] || { curl -fsSL -o "$f.part" "https://assets.mixkit.co/music/$n/$n.mp3" && mv "$f.part" "$f"; } || echo "  could not download ${m%%:*}; any music of your own works too"
done
./kairon.sh doctor
