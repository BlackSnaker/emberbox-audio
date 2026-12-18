#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
[[ $(uname -m) == arm64 ]]
export MACOSX_DEPLOYMENT_TARGET=14.0
root="$PWD/dist/mac-preview"
mkdir -p "$root"
stage=$(mktemp -d "$root/stage.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
app="$stage/Install Ember.app"
res="$app/Contents/Resources"
player="$res/Player/Contents"
runtime="$player/Resources/runtime"
mkdir -p "$app/Contents/MacOS" "$player/MacOS" "$runtime/.venv"
tools/macos/build-web.sh
tools/macos/build-launcher.sh
cp dist/Ember.app/Contents/Resources/Ember.icns "$res/"
cp "$res/Ember.icns" "$player/Resources/"
cp dist/Ember.app/Contents/Info.plist "$player/"
cp dist/Ember.app/Contents/MacOS/Ember "$player/MacOS/"
cp .venv/EmberMenu.dylib "$runtime/.venv/"
ditto .venv/EmberWeb.app "$runtime/.venv/EmberWeb.app"
git archive HEAD src assets tools/macos/{run.sh,check.py,graphics.py,smoke.py,audio.py,spectrum_test.py} LICENSE VERSION requirements{,-macos}.txt | tar -xf - -C "$runtime"
cp docs/media/preview/ember-mac.png "$res/cover.png"
cp tools/macos/preview/constraints.txt "$runtime/"
cp tools/macos/preview/{setup,prerequisites}.sh "$res/"
xcrun swiftc -target arm64-apple-macosx14.0 -O tools/macos/preview/Installer.swift -o "$app/Contents/MacOS/InstallEmber"
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Install Ember</string>
<key>CFBundleIdentifier</key><string>app.emberbox.music.preview.installer</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleExecutable</key><string>InstallEmber</string>
<key>CFBundleIconFile</key><string>Ember.icns</string>
<key>CFBundleShortVersionString</key><string>2.1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
</dict></plist>
PLIST
cp tools/macos/preview/Readme.txt "$stage/Read me first.txt"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
cd "$root"
file=Ember-2.1-Mac-Preview-1-arm64-r3.dmg
hdiutil create -quiet -ov -volname 'Ember for Mac' -fs HFS+ -format UDZO -srcfolder "$stage" "$file"
hdiutil verify "$file" >/dev/null
shasum -a 256 "$file" > "$file.sha256"
cat "$file.sha256"
