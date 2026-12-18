#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $(uname -s) == Darwin ]] || { echo "macOS required" >&2; exit 1; }
command -v brew >/dev/null || { echo "Install Homebrew from https://brew.sh" >&2; exit 1; }
brew install adwaita-icon-theme python gtk+3 gobject-introspection pkgconf librsvg mpv ffmpeg deno
"${EMBERBOX_PYTHON:-$(brew --prefix)/bin/python3}" -m venv .venv
.venv/bin/python -m pip install -r requirements-macos.txt
tools/macos/build-web.sh
tools/macos/build-launcher.sh
exec tools/macos/run.sh --check
