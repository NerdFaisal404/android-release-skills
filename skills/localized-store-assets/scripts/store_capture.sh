#!/usr/bin/env bash
# Capture store screens from one Android device with a clean status bar.
#
#   store_capture.sh --serial emulator-5554 --demo on
#   store_capture.sh --serial emulator-5554 --name 01-journey [--out .release/store-captures]
#   store_capture.sh --serial emulator-5554 --demo off
#
# --demo on puts System UI in demo mode: 12:00, full battery, full signal, no notification
# icons. --name saves the current screen as <out>/<group>/<name>.png, where the group
# (phone or tablet) comes from the smallest width. Rerunning a name replaces the file.
# Navigate to each screen yourself (or with the app's debug routes) between captures,
# then run --demo off. Captures are raw input for shot_plan.py and render_shots.py.
set -euo pipefail

SERIAL="" DEMO="" NAME="" OUT=".release/store-captures"
usage() { sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }
while [[ $# -gt 0 ]]; do
  case "$1" in
    --serial) SERIAL="$2"; shift 2 ;;
    --demo) DEMO="$2"; shift 2 ;;
    --name) NAME="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    -h|--help) usage 0 ;;
    *) echo "unknown option: $1" >&2; usage 2 ;;
  esac
done
command -v adb >/dev/null || { echo "SKIP capture: adb not found"; exit 2; }
[[ -n "$DEMO" || -n "$NAME" ]] || usage 2
[[ -z "$DEMO" || "$DEMO" == on || "$DEMO" == off ]] || { echo "error: --demo takes on or off" >&2; exit 2; }
[[ -z "$NAME" || "$NAME" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "error: --name uses letters, digits, . _ -" >&2; exit 2; }
if [[ -z "$SERIAL" ]]; then
  mapfile -t ready < <(adb devices | awk 'NR>1 && $2=="device" {print $1}')
  [[ ${#ready[@]} -eq 1 ]] || { echo "error: ${#ready[@]} devices ready; pass --serial" >&2; exit 2; }
  SERIAL="${ready[0]}"
fi
A=(adb -s "$SERIAL")
demo() { "${A[@]}" shell am broadcast -a com.android.systemui.demo -e command "$@" >/dev/null; }

if [[ "$DEMO" == on ]]; then
  "${A[@]}" shell settings put global sysui_demo_allowed 1 >/dev/null
  demo enter
  demo clock -e hhmm 1200
  demo battery -e level 100 -e plugged false
  demo network -e wifi show -e level 4
  demo network -e mobile show -e datatype none -e level 4
  demo notifications -e visible false
  echo "PASS demo: status bar set to 12:00, full battery and signal, no notification icons"
fi

if [[ -n "$NAME" ]]; then
  size="$("${A[@]}" shell wm size 2>/dev/null | tr -d '\r' | grep -oE '[0-9]+x[0-9]+' | tail -1 || true)"
  density="$("${A[@]}" shell wm density 2>/dev/null | tr -d '\r' | grep -oE '[0-9]+' | tail -1 || true)"
  group=phone
  if [[ -n "$size" && -n "$density" ]]; then
    w="${size%x*}" h="${size#*x}"
    short=$(( w < h ? w : h ))
    (( short * 160 / density >= 600 )) && group=tablet
  fi
  mkdir -p "$OUT/$group"
  shot="$OUT/$group/$NAME.png"
  "${A[@]}" exec-out screencap -p >"$shot.tmp"
  if [[ "$(head -c 4 "$shot.tmp" | od -An -tx1 | tr -d ' \n')" == 89504e47 ]]; then
    mv "$shot.tmp" "$shot"
    echo "PASS capture: $shot ($group ${size:-unknown size}); check it for dialogs, debug banners and personal data"
  else
    rm -f "$shot.tmp"
    echo "FAIL capture: screencap returned no PNG for $NAME"
    exit 1
  fi
fi

if [[ "$DEMO" == off ]]; then
  demo exit
  echo "PASS demo: status bar restored"
fi
