#!/bin/zsh
set -eu
cd "${0:A:h}"
H="$HOME/Library/Application Support/HarborLocal"
B=/Applications/Harbor.app/Contents
M="$PWD/BASELINE.sha256"
echo 'Comparing the original core snapshot with the current installation'
(cd "$H" && shasum -a 256 -c "$M")
cmp launcher/Harbor "$B/MacOS/Harbor"
cmp launcher/Info.plist "$B/Info.plist"
cmp Harbor.icns "$B/Resources/Harbor.icns"
for asset in .venv/bin/python image/bin/mflux-generate-flux2 speech/bin/python video/bin/ltx-2-mlx oMLX.app/Contents/MacOS/omlx-cluster-python q4run; do
  [[ -x "$H/$asset" ]] || { echo "Missing executable: $asset"; exit 1; }
done
for asset in flux ltx gemma whisper Qwen4-35B-A3B-Uncensored-MLX-oQ4e-MTP; do
  [[ -d "$H/$asset" ]] || { echo "Missing directory: $asset"; exit 1; }
done
echo 'PASS installed core hashes, launcher, icon and runtime paths. Model weights were not rehashed.'
echo 'Comparing the development copy with the original snapshot. Local edits will show differences.'
shasum -a 256 -c "$M"
