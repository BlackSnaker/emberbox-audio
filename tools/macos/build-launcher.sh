#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
app="dist/Ember.app/Contents"
mkdir -p "$app/MacOS" "$app/Resources" .venv/Ember.iconset
xcrun clang -fobjc-arc -dynamiclib -framework Cocoa tools/macos/Menu.m -o .venv/EmberMenu.dylib
for size in 16 32 128 256 512; do
    for scale in 1 2; do
        suffix=""
        if [[ $scale == 2 ]]; then suffix="@2x"; fi
        rsvg-convert -w "$((size*scale))" -o ".venv/Ember.iconset/icon_${size}x${size}${suffix}.png" assets/icon.svg
    done
done
iconutil -c icns .venv/Ember.iconset -o "$app/Resources/Ember.icns"
cat > "$app/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Ember</string>
<key>CFBundleIdentifier</key><string>app.emberbox.music</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleExecutable</key><string>Ember</string>
<key>CFBundleIconFile</key><string>Ember.icns</string>
</dict></plist>
PLIST
runtime="$app/Resources/runtime"
mkdir -p "$runtime/tools"
for component in src assets .venv tools/macos; do
    mkdir -p "$runtime/$component"
    rsync -a --exclude '__pycache__' --exclude '*.pyc' "$component/" "$runtime/$component/"
done
cat > "$app/MacOS/Ember" <<'LAUNCH'
#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export EMBER_BUNDLED=1
exec "$(dirname "$0")/../Resources/runtime/tools/macos/run.sh" "$@"
LAUNCH
chmod +x "$app/MacOS/Ember"
