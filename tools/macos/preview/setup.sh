#!/bin/bash
set -euo pipefail
umask 022
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_UPGRADE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
unset PYTHONHOME PYTHONPATH VIRTUAL_ENV
apps="${1:-$HOME/Applications}"
app="$apps/Ember 2.1 Mac Preview 1.app"
runtime="$app/Contents/Resources/runtime"
mkdir -p "$apps"
if [[ -e "$app" || -L "$app" ]]; then
    echo "Destination already exists: $app"
    exit 12
fi
source ./prerequisites.sh
brew_bin="${EMBER_BREW:-/opt/homebrew/bin/brew}"
prepare_mac
echo 'STEP 1'
prefix=$("$brew_bin" --prefix) || prefix=""
if [[ ! -x "$prefix/bin/brew" && -L "$brew_bin" ]]; then
    brew_bin=$(/bin/realpath "$brew_bin") || exit 14
    prefix=$("$brew_bin" --prefix) || exit 14
fi
[[ "$prefix" == /* && -x "$prefix/bin/brew" ]] || exit 14
export PATH="$prefix/bin:$prefix/sbin:$PATH"
echo "Homebrew: $prefix"
if [[ "$prefix" == /usr/local ]] && "$brew_bin" config | grep -q '^Rosetta 2: true'; then exit 13; fi
missing=()
for package in python@3.14 adwaita-icon-theme gtk+3 gobject-introspection pkgconf librsvg mpv ffmpeg deno; do
    [[ -d "$prefix/opt/$package" ]] || missing+=("$package")
done
if (( ${#missing[@]} )); then
    echo "COMPONENT Homebrew · ${missing[*]}"
    "$brew_bin" install "${missing[@]}"
fi
echo 'STEP 2'
echo 'COMPONENT Ember.app'
mkdir "$app"
# Clean up only the fresh directory reserved by this run.
trap 'rm -rf -- "$app"' EXIT
/usr/bin/ditto "Player" "$app"
cd "$runtime"
python="$prefix/opt/python@3.14/bin/python3.14"
[[ $("$python" -c 'import platform; print(platform.machine())') == arm64 ]] || exit 13
printf '%s\n' "$prefix" > .brew-prefix
echo 'COMPONENT Python 3.14 · venv'
"$python" -m venv .venv
echo 'STEP 3'
.venv/bin/python -m pip install --progress-bar raw --timeout 45 --retries 3 --no-input -c constraints.txt -r requirements-macos.txt
echo 'COMPONENT pip check'
.venv/bin/python -m pip check
echo 'STEP 4'
echo 'COMPONENT Quartz · CoreAudio'
"$app/Contents/MacOS/Ember" --check
trap - EXIT
echo 'DONE'
