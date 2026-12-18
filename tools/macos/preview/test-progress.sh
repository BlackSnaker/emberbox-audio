#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
sed '/^final class Installer:/,$d' Installer.swift > "$tmp/main.swift"
cat >> "$tmp/main.swift" <<'SWIFT'
var status = InstallStatus(stage:6)
status.receive("Progress 0 of 10000000",now:0)
status.receive("Progress 2000000 of 10000000",now:2)
assert(status.fraction == 0.2 && status.rate == 1000000)
assert(status.display(2).contains("20%") && status.display(2).contains("00:08"))
status.receive("Progress 2000000 of 10000000",now:80)
assert(status.display(93).contains("91"))
status.receive("Progress 100 of 10000000",now:94)
assert(status.rate == 0)
status.receive("Downloading numpy.whl",now:95)
assert(status.component == "numpy.whl" && status.fraction == nil)
status.receive("Progress 500 of 0",now:96)
assert(!status.display(96).contains("%"))
status.receive("Error: No space left on device",now:97)
assert(!status.hint.isEmpty)
print("Download progress, speed, ETA, stall detection, retries and error hints OK")
SWIFT
xcrun swift "$tmp/main.swift"
