#!/bin/sh
set -e

SAMPLES_DIR="${RTSP_SAMPLES_DIR:-/samples}"
ARCHIVE="/videos/Video.rar"

mkdir -p "$SAMPLES_DIR"
if [ -f "$ARCHIVE" ] && [ -z "$(ls -A "$SAMPLES_DIR"/*.mp4 2>/dev/null)" ]; then
  echo "[simulator] распаковка $ARCHIVE → $SAMPLES_DIR"
  unar -f -D -o "$SAMPLES_DIR" "$ARCHIVE"
fi

exec uv run python main.py
