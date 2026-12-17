#!/bin/zsh
# DENBOX AI launcher (becomes "DENBOX AI.app/Contents/MacOS/DENBOX AI").
# The program and its Python runtime are inside this app and are never changed. Chats, files, settings and
# downloaded models live in the data folder. Nothing else needs to be installed.
# Optional: on a Mac that already has the Harbor runtime (oMLX, an oMLX model, picture, video and speech
# engines), those are linked so they keep working. They are never copied, changed or downloaded here.
umask 077
setopt null_glob
CODE="${0:A:h:h}/Resources/denbox"
RUNTIME="${0:A:h:h}/Resources/runtime"
DATA="${DENBOX_HOME:-$HOME/Library/Application Support/DENBOX AI}"
EXTRAS="${DENBOX_RUNTIME:-$HOME/Library/Application Support/HarborLocal}"
OPTIONAL=(oMLX.app Qwen4-35B-A3B-Uncensored-MLX-oQ4e-MTP image video speech flux ltx gemma whisper)

note() { print -r -- "$(date '+%F %T') launcher: $1" >>"$DATA/app.log" }

ask() {
  [[ -n "${DENBOX_HEADLESS:-}" ]] && { print -r -- "$1" >&2; return 1 }
  /usr/bin/osascript - "$1" "$2" <<'EOF' 2>/dev/null
on run argv
  set b to button returned of (display dialog (item 1 of argv) with title "DENBOX AI" buttons {"Quit", item 2 of argv} default button 2 cancel button "Quit" with icon caution)
  return b
end run
EOF
}

mkdir -p "$DATA" || exit 1
chmod 700 "$DATA"
[[ -d "$CODE" && -f "$CODE/release.py" && -x "$RUNTIME/bin/python3" ]] || { ask "This copy of DENBOX AI is incomplete. Download it again." "OK"; exit 1 }
[[ "$(/usr/bin/uname -m)" == arm64 ]] || { ask "DENBOX AI needs a Mac with Apple silicon (M1 or later)." "OK"; exit 1 }
# Rotate the log so it never grows without bound (one older copy is kept).
[[ -f "$DATA/app.log" && $(stat -f %z "$DATA/app.log") -gt 5000000 ]] && mv -f "$DATA/app.log" "$DATA/app.log.1"

# Point the data folder at this copy of the code and at the runtime. Only links are ever replaced.
link() {
  if [[ -L "$2" || ! -e "$2" ]]; then ln -sfn "$1" "$2"
  else note "refusing to replace $2, which is not a link"; ask "DENBOX AI found an unexpected file in its data folder: ${2:t}. It was left untouched." "OK"; exit 3
  fi
}
for l in "$DATA"/*(-@) "$DATA"/.*(-@); do rm -f "$l"; done
for f in "$CODE"/*; do link "$f" "$DATA/${f:t}"; done
link "$RUNTIME" "$DATA/denbox-runtime"
for a in $OPTIONAL; do
  if [[ -e "$EXTRAS/$a" ]]; then link "$EXTRAS/$a" "$DATA/$a"; elif [[ -L "$DATA/$a" ]]; then rm -f "$DATA/$a"; fi
done
# One GPU lock per Mac: shared with an existing Harbor runtime when there is one.
if [[ -f "$EXTRAS/gpu.lock" && ( -L "$DATA/gpu.lock" || ! -e "$DATA/gpu.lock" ) ]]; then link "$EXTRAS/gpu.lock" "$DATA/gpu.lock"
elif [[ ! -e "$DATA/gpu.lock" ]]; then : >"$DATA/gpu.lock"; fi
[[ -L "$DATA/.venv" ]] && rm -f "$DATA/.venv"   # left by version 0.9.0, which used the Harbor runtime
mkdir -p "$DATA/artifacts" "$DATA/hf-local"
note "starting from ${CODE:h:h:h}; extras from ${EXTRAS} where present"
cd "$DATA" || exit 1
exec ./denbox-runtime/bin/python3 -I release.py >>app.log 2>&1
