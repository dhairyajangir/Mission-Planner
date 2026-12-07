#!/usr/bin/env bash
set -euo pipefail
exec > /evidence/observation.log 2>&1
date -u
cat /proc/net/dev
ls -l /dev
mono --version
sha256sum MissionPlanner.exe MissionPlanner.Utilities.dll MissionPlanner.Comms.dll MissionPlanner.Controls.dll
mkdir -p "$HOME/.config" "$HOME/.local/share" /tmp/.X11-unix
chmod 1777 /tmp/.X11-unix
mkdir -p /tmp/fb
Xvfb "$DISPLAY" -fbdir /tmp/fb -screen 0 1280x800x24 -nolisten tcp > /evidence/xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for ((i=0;i<30;i++)); do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep 0.2
done
xdpyinfo >/evidence/display.txt
if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then
    xdotool keydown Shift_L
    echo 'Holding Shift during startup (built-in skip-plugin path).'
elif [[ "${SKIP_STARTUP_PLUGINS:-0}" == 2 ]]; then
    profile="$XDG_DATA_HOME/Mission Planner"
    mkdir -p "$profile"
    plugins=$(find /opt/mp/plugins -maxdepth 1 -type f \( -iname '*.cs' -o -iname '*.dll' \) -printf '%f\n' | tr '[:upper:]' '[:lower:]' | sort | paste -sd ';')
    printf '<?xml version="1.0" encoding="utf-8"?>\n<Config><DisabledPlugins>%s</DisabledPlugins></Config>\n' "$plugins" >"$profile/config.xml"
    cp "$profile/config.xml" /evidence/initial-user-config.xml
    echo 'Preloaded only DisabledPlugins in the fresh guest profile.'
fi
mono --interp MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" 2>/dev/null || true' EXIT
snapshot() {
    for attempt in {1..6}; do xwininfo -root -tree > "/evidence/windows-$1.txt" && break; sleep 1; done
    cp /tmp/fb/Xvfb_screen0 "/evidence/screen-$1.xwd"
}
if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then
    sleep 38
    xdotool keyup Shift_L
    echo 'Released Shift.'
elif [[ "${SKIP_STARTUP_PLUGINS:-0}" == 2 ]]; then
    for ((i=0;i<220;i++)); do
        if grep -Fq 'appload time' /evidence/release.log; then break; fi
        sleep 1
    done
else
for ((i=0;i<120;i++)); do
    if xdotool search --onlyvisible --name 'Restart Mission Planner to enable Drone ID Tab' >/dev/null 2>&1; then
        snapshot drone-id
        xdotool mousemove 523 94 click 1
        echo "Dismissed observed Drone ID informational message at (523,94)."
        break
    fi
    sleep 1
done
fi
sleep 6
snapshot startup
set -euo pipefail
wait_window() {
    local pattern="$1" candidate
    for ((i=0;i<90;i++)); do
        candidate=$(xdotool search --onlyvisible --name "$pattern" 2>/dev/null | head -1 || true)
        if [[ -n "$candidate" ]]; then printf '%s' "$candidate"; return 0; fi
        kill -0 "$app_pid" || return 1
        sleep 1
    done
    return 1
}
grep -Fq 'appload time' /evidence/release.log
main=$(xdotool search --onlyvisible --maxdepth 1 --name '^Mission Planner' | head -1)
xdotool windowfocus "$main"
echo "$(date -u +%FT%TZ) open Ctrl+F tools"
xdotool key --clearmodifiers ctrl+f
tool=$(wait_window '^mag calb log$')
sleep 3
snapshot tools
xwininfo -id "$tool" > /evidence/tool.txt
echo "$(date -u +%FT%TZ) click named mag calb log"
xdotool mousemove --window "$tool" 40 6 click 1
wait_window '^Open$'
sleep 3
snapshot picker
echo "$(date -u +%FT%TZ) open archived one-heartbeat fixture"
xdotool type --clearmodifiers /evidence/control.tlog
xdotool key --clearmodifiers Return
for ((i=0;i<75;i++)); do
    if grep -Fq 'Extracted 0 data points' /evidence/release.log; then break; fi
    sleep 1
done
sleep 4
xdotool mousemove 1200 740
snapshot result
xwd -silent -root -out /evidence/result-root.xwd
sha256sum /evidence/control.tlog
