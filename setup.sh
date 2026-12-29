#!/usr/bin/env bash
set -euo pipefail

echo "=== Bootstrapping Creator Studio on Ubuntu/Debian ==="
sudo apt-get update -qq
sudo apt-get install -y -qq ffmpeg libcairo2-dev pkg-config fonts-liberation fonts-dejavu-core fonts-noto-color-emoji jq

python3 -m pip install -q --upgrade pip
python3 -m pip install -q numpy scipy pillow opencv-python-headless faster-whisper playwright requests yt-dlp google-api-python-client google-auth-oauthlib

# Ensure Chromium is installed for Playwright (skip if Google Chrome already present)
if [ ! -x /usr/bin/google-chrome ]; then
  python3 -m playwright install chromium
fi

# Install local offline fonts for deterministic rendering
VENDOR_DIR="${HOME}/video-skills-bench/vendor"
mkdir -p "$VENDOR_DIR"
if [ ! -d "$VENDOR_DIR/node_modules/@fontsource/inter" ]; then
  (cd "$VENDOR_DIR" && npm init -y >/dev/null 2>&1 && npm install --silent @fontsource/inter @fontsource/poppins @fontsource/playfair-display @fontsource/jetbrains-mono)
fi

echo "=== Setup complete! Check Drive & refs with: python3 scripts/drive_sync.py list-refs ==="
