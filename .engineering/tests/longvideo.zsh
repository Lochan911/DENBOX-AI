#!/bin/zsh
# REAL Whisper and Qwen4, SYNTHETIC video. "before" uses the app's files of the commit given; nothing of the owner is opened except the linked model folders.
set -eu; cd "${0:A:h}/../.."; H="$HOME/Library/Application Support/HarborLocal"; D=$(mktemp -d "${TMPDIR:-/tmp}/HarborDev.XXXXXXXX"); D=${D:A}
mkdir "$D/app"; if [[ "$1" == before ]]; then git archive "$2" | tar -x -C "$D/app"; else cp *.py q4run q4.json "$D/app/"; fi
for a in .venv speech oMLX.app whisper Qwen4-35B-A3B-Uncensored-MLX-oQ4e-MTP gpu.lock; do ln -sfn "$H/$a" "$D/app/$a"; done; R=${:-build/runtime}; ln -s "${R:A}" "$D/app/denbox-runtime"
cp .engineering/tests/longvideo.py "$D/app/"; cd "$D/app"; [[ "${3:-}" == parts || ! -f "${TMPDIR}/denbox-long.mp4" ]] || cp "${TMPDIR}/denbox-long.mp4" long.mp4; ./denbox-runtime/bin/python3 -IB longvideo.py "${3:-Balanced}"; [[ "${3:-}" == parts ]] || cp long.mp4 "${TMPDIR}/denbox-long.mp4"; cd /; rm -rf "$D"
