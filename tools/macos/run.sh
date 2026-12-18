#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $(uname -s) == Darwin ]] || { echo "macOS required" >&2; exit 1; }
[[ -x .venv/bin/python ]] || { echo "Run tools/macos/install.sh first" >&2; exit 1; }
prefix=$(brew --prefix)
export PATH="$PWD/.venv/bin:$prefix/bin:$PATH"
export DYLD_FALLBACK_LIBRARY_PATH="$prefix/lib:/usr/local/lib:/usr/lib"
export GI_TYPELIB_PATH="$prefix/lib/girepository-1.0"
export XDG_DATA_DIRS="$prefix/share:/usr/share"
export GDK_BACKEND=quartz
if [[ -z ${EMBERBOX_LANGUAGE:-} ]]; then
    language=$(/usr/bin/defaults read -g AppleLanguages 2>/dev/null | sed -n '2p' || true)
    if [[ $language == *ru-* ]]; then export EMBERBOX_LANGUAGE=ru; fi
fi
export PYTHONPATH="$PWD/src"
if [[ ${1:-} == --test ]]; then
    exec .venv/bin/python -B -m unittest discover -s tests -p 'test_macos*.py'
fi
if [[ ${1:-} == --spectrum ]]; then
    exec .venv/bin/python -B tools/macos/spectrum_test.py
fi
if [[ ${1:-} == --mirror-benchmark ]]; then
    exec .venv/bin/python -B -X faulthandler tools/macos/mirror_benchmark.py
fi
if [[ ${1:-} == --benchmark ]]; then
    exec .venv/bin/python -B -X faulthandler tools/macos/benchmark.py
fi
if [[ ${1:-} == --audio ]]; then
    exec .venv/bin/python -B tools/macos/audio.py
fi
if [[ ${1:-} == --smoke ]]; then
    exec .venv/bin/python -B -X faulthandler tools/macos/smoke.py
fi
if [[ ${1:-} == --check ]]; then
    exec .venv/bin/python -B tools/macos/check.py
fi
helper=.venv/EmberWeb.app/Contents/MacOS/EmberWeb
if [[ ! -x "$helper" || tools/macos/WebPlayer.swift -nt "$helper" ]]; then
    tools/macos/build-web.sh || echo 'WebKit helper unavailable' >&2
fi
if [[ ${1:-} == --test-apple-playback ]]; then
    exec .venv/bin/python -B tools/macos/apple_playback_test.py
fi
mkdir -p "$HOME/Library/Logs/Ember"
exec .venv/bin/python -B -X faulthandler src/widget.py "$@" 2> >(tee -a "$HOME/Library/Logs/Ember/launch.log" >&2)
