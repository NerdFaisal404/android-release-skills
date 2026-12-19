#!/usr/bin/env bash
# Launch smoke test on one Android device, with per-app locale switching and screenshots.
#
#   qa_run.sh --serial emulator-5554 --package com.example.app [--apk app.apk] [--fresh]
#             [--locales en-US,tr-TR,ar] [--out .release/qa] [--wait 6] [--state .release/state.json] [--force]
#
# It installs (optional), launches, captures the first screen, checks that the process is
# alive, and scans the crash buffer, once per locale. Screens are for the agent to inspect.
# It does not tap through onboarding or the primary flow; the agent still does that.
# --fresh uninstalls first and erases the app's data: use it only with the operator's consent.
# With --state, a device and locale that already passed on the installed build is skipped (--force reruns).
# Captures keep fixed names per device and locale, so a rerun replaces them instead of adding files.
set -euo pipefail

SERIAL="" PACKAGE="" APK="" FRESH=0 LOCALES="" OUT=".release/qa" WAIT=6 STATE="" FORCE=0
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }
while [[ $# -gt 0 ]]; do
  case "$1" in
    --serial) SERIAL="$2"; shift 2 ;;
    --package) PACKAGE="$2"; shift 2 ;;
    --apk) APK="$2"; shift 2 ;;
    --fresh) FRESH=1; shift ;;
    --locales) LOCALES="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    --wait) WAIT="$2"; shift 2 ;;
    --state) STATE="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    -h|--help) usage 0 ;;
    *) echo "unknown option: $1" >&2; usage 2 ;;
  esac
done
[[ -n "$PACKAGE" ]] || { echo "error: --package is required" >&2; exit 2; }
command -v adb >/dev/null || { echo "error: adb not found" >&2; exit 2; }
[[ -z "$APK" || -f "$APK" ]] || { echo "error: $APK not found" >&2; exit 2; }
[[ $FRESH -eq 0 || -n "$APK" ]] || { echo "error: --fresh needs --apk to reinstall" >&2; exit 2; }

if [[ -z "$SERIAL" ]]; then
  mapfile -t ready < <(adb devices | awk 'NR>1 && $2=="device" {print $1}')
  [[ ${#ready[@]} -eq 1 ]] || { echo "error: ${#ready[@]} devices ready; pass --serial" >&2; exit 2; }
  SERIAL="${ready[0]}"
fi

A=(adb -s "$SERIAL")
sh_() { "${A[@]}" shell "$@" 2>/dev/null | tr -d '\r'; }
FAILS=0
results=()
emit() { # status id detail [locale]
  printf '%-4s %-22s %s\n' "$1" "$2${4:+ $4}" "$3"
  if [[ "$1" == FAIL ]]; then FAILS=$((FAILS + 1)); fi
  results+=("$1|$2|$3|${4:-}")
}

model="$(sh_ getprop ro.product.model || true)"
api="$(sh_ getprop ro.build.version.sdk || true)"
api="${api:-0}"
kind=physical
if [[ "$SERIAL" == emulator-* || "$(sh_ getprop ro.kernel.qemu || true)" == 1 ]]; then kind=emulator; fi
size="$(sh_ wm size | grep -oE '[0-9]+x[0-9]+' | tail -1 || true)"
density="$(sh_ wm density | grep -oE '[0-9]+' | tail -1 || true)"
form=unknown sw=0
if [[ -n "$size" && -n "$density" ]]; then
  w="${size%x*}" h="${size#*x}"
  short=$(( w < h ? w : h ))
  sw=$(( short * 160 / density ))
  form=$([[ $sw -ge 600 ]] && echo tablet || echo phone)
fi
DEVICE="$model $kind API $api ${form} sw${sw}dp"
mkdir -p "$OUT"
echo "INFO device                 $SERIAL | $DEVICE"

if [[ -n "$APK" ]]; then
  if [[ $FRESH -eq 1 ]]; then
    "${A[@]}" uninstall "$PACKAGE" >/dev/null 2>&1 || true
  fi
  if out="$("${A[@]}" install -r "$APK" 2>&1)" && grep -q Success <<<"$out"; then
    emit PASS qa:install "$( [[ $FRESH -eq 1 ]] && echo fresh || echo in-place ) $(basename "$APK")"
  else
    emit FAIL qa:install "$(tail -1 <<<"$out")"
  fi
fi

if ! grep -q '^package:' <<<"$(sh_ pm path "$PACKAGE" || true)"; then
  emit FAIL qa:installed "$PACKAGE is not installed on $SERIAL"
  exit 1
fi
vcode="$(sh_ dumpsys package "$PACKAGE" | grep -oE 'versionCode=[0-9]+' | head -1 | cut -d= -f2 || true)"
vname="$(sh_ dumpsys package "$PACKAGE" | grep -oE 'versionName=[^ ]+' | head -1 | cut -d= -f2 || true)"
echo "INFO build                  $PACKAGE $vname ($vcode)"

slug="$(tr -c 'A-Za-z0-9._-' '_' <<<"${model}-${form}" | sed 's/_*$//')"

launch_check() { # label
  local label="$1" shot pid crash loc_arg=""
  [[ "$label" == default ]] || loc_arg="$label"
  if [[ -n "$STATE" && $FORCE -eq 0 && -f "$STATE" ]] && python3 "$SCRIPT_DIR/release_state.py" --state "$STATE" has \
      --id qa:launch --device "$DEVICE" --locale "$loc_arg" ${vcode:+--version-code "$vcode"}; then
    printf '%-4s %-22s %s\n' SKIP "qa:launch${loc_arg:+ $loc_arg}" "already passed on this build; --force to rerun"
    return
  fi
  "${A[@]}" logcat -c >/dev/null 2>&1 || true
  sh_ am force-stop "$PACKAGE" >/dev/null || true
  sh_ monkey -p "$PACKAGE" -c android.intent.category.LAUNCHER 1 >/dev/null || true
  sleep "$WAIT"
  shot="$OUT/${slug}-${label}-launch.png"
  "${A[@]}" exec-out screencap -p >"$shot" 2>/dev/null || rm -f "$shot"
  pid="$(sh_ pidof "$PACKAGE" || true)"
  crash="$( { sh_ logcat -d -b crash; sh_ logcat -d -s AndroidRuntime:E ActivityManager:E; } \
    | grep -E "Process: $PACKAGE|ANR in $PACKAGE|FATAL EXCEPTION" | head -3 | tr '\n' ' ' || true)"
  if [[ -n "$crash" ]]; then
    emit FAIL qa:launch "crash or ANR: ${crash:0:180}" "$loc_arg"
  elif [[ -z "$pid" ]]; then
    emit FAIL qa:launch "process not running after ${WAIT}s" "$loc_arg"
  else
    emit PASS qa:launch "${shot}" "$loc_arg"
  fi
}

launch_check default

if [[ -n "$LOCALES" ]]; then
  if [[ "$api" -lt 33 ]]; then
    emit SKIP qa:locale-switch "API $api < 33: switch the system language manually"
  else
    original="$(sh_ cmd locale get-app-locales "$PACKAGE" | grep -oE '\[[^]]*\]' | tr -d '[] ' || true)"
    IFS=',' read -r -a list <<<"$LOCALES"
    for loc in "${list[@]}"; do
      if grep -qi 'error\|exception' <<<"$(sh_ cmd locale set-app-locales "$PACKAGE" --locales "$loc" || true)"; then
        emit FAIL qa:launch "could not set app locale $loc" "$loc"
        continue
      fi
      launch_check "$loc"
    done
    sh_ cmd locale set-app-locales "$PACKAGE" --locales "$original" >/dev/null || true
  fi
fi

summary="$OUT/${slug}-summary.txt"
{ echo "device=$SERIAL | $DEVICE"; echo "build=$PACKAGE $vname ($vcode)"; printf '%s\n' "${results[@]}"; } >"$summary"

if [[ -n "$STATE" ]]; then
  for row in "${results[@]}"; do
    IFS='|' read -r st id detail loc <<<"$row"
    case "$st" in PASS) s=passed ;; FAIL) s=failed ;; *) s=not_run ;; esac
    ev=""; if [[ "$detail" == *.png ]]; then ev="$detail"; fi
    python3 "$SCRIPT_DIR/release_state.py" --state "$STATE" record --id "$id" \
      --status "$s" --device "$DEVICE" --locale "$loc" --evidence "$ev" \
      --note "$([[ -z "$ev" ]] && echo "${detail:0:150}")" ${vcode:+--version-code "$vcode"} >/dev/null
  done
  echo "INFO state                  recorded in $STATE"
fi

echo "INFO next                   inspect the screenshots, then walk onboarding, home, the primary flow and the launcher icon by hand"
[[ $FAILS -eq 0 ]]
