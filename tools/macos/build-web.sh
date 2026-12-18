#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
app=.venv/EmberWeb.app/Contents
mkdir -p "$app/MacOS"
cat > "$app/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>EmberWeb</string>
<key>CFBundleIdentifier</key><string>app.emberbox.music.webplayer</string>
<key>CFBundleName</key><string>Ember Music</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>LSUIElement</key><true/>
</dict></plist>
PLIST
MACOSX_DEPLOYMENT_TARGET=14.0 xcrun swiftc -target "$(uname -m)-apple-macosx14.0" -O tools/macos/WebPlayer.swift -o "$app/MacOS/EmberWeb"
