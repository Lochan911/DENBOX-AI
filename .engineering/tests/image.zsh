#!/bin/zsh
set -eu
D=${1:?provide dist directory}
M=$(mktemp -d "${TMPDIR:-/tmp}/denbox-mount.XXXXXXXX")
trap 'diskutil eject "$M" && rmdir "$M"' EXIT
diskutil image attach --readOnly --nobrowse --mountPoint "$M" "$D/DENBOX-AI-0.10.0-macOS-arm64.dmg"
A="$M/DENBOX AI.app"
codesign --verify --deep --strict "$A"
codesign -dv --verbose=2 "$A" 2>&1 |grep -E 'Signature=|TeamIdentifier='
diff -qr --no-dereference "$D/DENBOX AI.app" "$A"
echo 'Bundle content comparison passed'
spctl -a -vv --type execute "$A"
