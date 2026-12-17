#!/bin/zsh
# Dexter-1 in isolation: no network, no files of the owner, no mouse or windows. Nothing of it is part of the app.
set -eu; OUT=${2:+${2:A}}; cd "${0:A:h}/../.."; R=${:-build/runtime}; R=${R:A}; L=$PWD/build/lab/dexter; T=$(mktemp -d); T=${T:A}
W=$PWD; P="(version 1)(allow default)(deny network*)(deny file-read* (subpath \"$HOME\"))(allow file-read-metadata)(allow file-read* (subpath \"$L\") (subpath \"$PWD/build/runtime\") (subpath \"${R}\") (literal \"$PWD/.engineering/tests/dexter.py\"))(deny file-write*)(allow file-write* (subpath \"$T\") (subpath \"/private/var/folders\") (literal \"/dev/null\"))(deny mach-lookup (global-name \"com.apple.windowserver.active\"))"
cd "$T"; env -i HOME=$T TMPDIR=$T PATH=/usr/bin:/bin HF_HUB_OFFLINE=1 WANDB_MODE=disabled /usr/bin/sandbox-exec -p "$P" "$L/env/bin/python" -IB "$W/.engineering/tests/dexter.py" "$L" "${1:-20}" "$T" 2>&1 | grep -v "^WARNING\|^OMP"; [[ -z "$OUT" ]] || cp "$T"/*.png "$T/asked.json" "$OUT/"; cd /; rm -rf "$T"
