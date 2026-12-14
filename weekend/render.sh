#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p films
manim -ql -a --media_dir ../.render scenes.py
for scene in Friday Tokens Stack Space Means Mask Rank; do
  ffmpeg -loglevel error -y -i "../.render/videos/scenes/480p15/$scene.mp4" -c:v libx264 -crf 24 -pix_fmt yuv420p -movflags +faststart "films/$scene.mp4"
done
