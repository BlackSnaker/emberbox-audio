# Sourced by setup.sh. Only Apple's Installer handles privileged operations.
verify_homebrew() {
    local digest
    digest=$(/usr/bin/shasum -a 256 "$1") || return 1
    [[ "${digest%% *}" == e202a560faad3b2e81c734789dccdfd7bd60f511eff15861d9e9c4464cce773b ]] || return 1
    /usr/sbin/pkgutil --check-signature "$1"
}

install_homebrew() (
    set -eu
    local work pkg
    work=$(mktemp -d "${TMPDIR:-/tmp}/ember-brew.XXXXXXXX")
    trap 'rm -rf -- "$work"' EXIT
    pkg="$work/Homebrew.pkg"
    echo 'STEP 6'
    /usr/bin/curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
        --speed-limit 128 --speed-time 90 --retry 2 --connect-timeout 30 --max-time 1200 \
        https://github.com/Homebrew/brew/releases/download/7.0.21/Homebrew.pkg -o "$pkg" &
    local pid=$! size=0 last=-1
    while kill -0 "$pid" 2>/dev/null; do
        size=$(stat -f %z "$pkg" 2>/dev/null || echo 0)
        if [[ "$size" != "$last" ]]; then
            echo "Progress $size of 159396279"
            last=$size
        fi
        sleep 1
    done
    wait "$pid" || exit 16
    echo "Progress $(stat -f %z "$pkg") of 159396279"
    echo 'COMPONENT Homebrew.pkg · SHA-256'
    verify_homebrew "$pkg" || exit 17
    echo 'STEP 7'
    /usr/bin/open -n -W -a /System/Library/CoreServices/Installer.app "$pkg" || exit 18
    [[ -x /opt/homebrew/bin/brew ]] || exit 18
)

prepare_mac() {
    local waited=0
    if ! /usr/bin/xcode-select -p >/dev/null 2>&1 || ! /usr/bin/xcrun --find clang >/dev/null 2>&1; then
        echo 'STEP 5'
        /usr/bin/xcode-select --install || return 15
        until /usr/bin/xcode-select -p >/dev/null 2>&1 && /usr/bin/xcrun --find clang >/dev/null 2>&1; do
            sleep 3
            waited=$((waited+3))
            if (( waited >= 3600 )); then return 15; fi
        done
    fi
    if [[ ! -x "$brew_bin" ]]; then
        install_homebrew
        brew_bin=/opt/homebrew/bin/brew
    fi
}
