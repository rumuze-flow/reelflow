#!/usr/bin/env bash
# Build a tiny synthetic clip with ffmpeg. No third-party footage, nothing to license.
set -euo pipefail
out="${1:-sample.mp4}"
ffmpeg -y -v error \
  -f lavfi -i "color=c=0x2b3a55:s=1080x1920:r=30:d=3" \
  -f lavfi -i "testsrc2=s=360x640:r=30:d=3" \
  -f lavfi -i "sine=frequency=440:duration=3" \
  -filter_complex "[0:v][1:v]overlay=x=(W-w)/2:y=(H-h)/2:shortest=1[v]" \
  -map "[v]" -map 2:a -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a aac -shortest "$out"
echo "wrote $out (synthetic)"
