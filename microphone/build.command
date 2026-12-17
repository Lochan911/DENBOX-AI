#!/bin/zsh
# Builds the microphone helper from main.swift with Apple's own tools. A rebuilt helper has to ask for permission again.
set -eu
cd "${0:A:h}"
B="DENBOX Microphone.app"; T=$(mktemp -d); mkdir -p "$T/$B/Contents/MacOS"
cp Info.plist "$T/$B/Contents/Info.plist"
swiftc -O -target arm64-apple-macos14.0 main.swift -o "$T/$B/Contents/MacOS/DENBOX Microphone"
codesign --force --sign - "$T/$B"; codesign --verify --strict "$T/$B"
[[ -d "$B" ]] && mv "$B" "$T/old.app"; mv "$T/$B" "$B"; rm -r "$T"
echo "Built microphone/$B"
