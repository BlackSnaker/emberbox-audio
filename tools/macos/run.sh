#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $(uname -s) == Darwin ]] || { echo "macOS required" >&2; exit 1; }
[[ -x .venv/bin/python ]] || { echo "Run tools/macos/install.sh first" >&2; exit 1; }
if [[ -f .brew-prefix ]]; then
    IFS= read -r prefix < .brew-prefix
else
    prefix=$(brew --prefix)
fi
export PATH="$PWD/.venv/bin:$prefix/bin:$PATH"
export DYLD_FALLBACK_LIBRARY_PATH="$prefix/lib:/usr/local/lib:/usr/lib"
export GI_TYPELIB_PATH="$prefix/lib/girepository-1.0"
export XDG_DATA_DIRS="$prefix/share:/usr/share"
export GDK_BACKEND=quartz
# Framework Python may have no OpenSSL trust store until Install Certificates
# has run. Keep an existing trust configuration and never disable verification.
if [[ -z ${SSL_CERT_FILE:-} && -z ${SSL_CERT_DIR:-} ]]; then
    ca_file=$(.venv/bin/python -B -c 'import ssl
if not ssl.create_default_context().get_ca_certs():
    import certifi
    print(certifi.where())')
    if [[ -n "$ca_file" ]]; then export SSL_CERT_FILE="$ca_file"; fi
fi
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
if [[ -z ${EMBER_BUNDLED:-} ]] && [[ ! -x "$helper" || tools/macos/WebPlayer.swift -nt "$helper" ]]; then
    tools/macos/build-web.sh || echo 'WebKit helper unavailable' >&2
fi
if [[ ${1:-} == --test-apple-playback ]]; then
    exec .venv/bin/python -B tools/macos/apple_playback_test.py
fi
if [[ -z ${EMBER_BUNDLED:-} ]] && [[ ! -f .venv/EmberMenu.dylib || ! -x dist/Ember.app/Contents/MacOS/Ember || tools/macos/Menu.m -nt .venv/EmberMenu.dylib || assets/icon.svg -nt dist/Ember.app/Contents/Resources/Ember.icns ]]; then
    tools/macos/build-launcher.sh
fi
mkdir -p "$HOME/Library/Logs/Ember"
exec .venv/bin/python -B -X faulthandler src/widget.py "$@" 2> >(tee -a "$HOME/Library/Logs/Ember/launch.log" >&2)
