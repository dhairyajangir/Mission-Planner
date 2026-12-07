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
mkdir -p /tmp/framebuffer
Xvfb "$DISPLAY" -fbdir /tmp/framebuffer -screen 0 1280x800x24 -nolisten tcp > /evidence/xvfb.log 2>&1 &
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
    printf '<?xml version="1.0" encoding="utf-8"?>\n<Config><AutoConnect>[]</AutoConnect><sitl_download_version>3</sitl_download_version><DisabledPlugins>%s</DisabledPlugins></Config>\n' "$plugins" >"$profile/config.xml"
    cp "$profile/config.xml" /evidence/initial-user-config.xml
    echo 'Preloaded only DisabledPlugins in the fresh guest profile.'
fi
mono MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" 2>/dev/null || true' EXIT
snapshot() {
    xwininfo -root -tree > "/evidence/windows-$1.txt"
    cp /tmp/framebuffer/Xvfb_screen0 "/evidence/screen-$1.xwd"
}
if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then
    sleep 38
    xdotool keyup Shift_L
    echo 'Released Shift.'
elif [[ "${SKIP_STARTUP_PLUGINS:-0}" == 2 ]]; then
    for ((i=0;i<180;i++)); do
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
grep -Fq 'appload time' /evidence/release.log
record_state() {
    find "$HOME" -type f -ipath '*/sitl/*' -printf '%P\n' | sort >"/evidence/$1-cache.txt"
    for process in /proc/[0-9]*/comm; do
        cat "$process" 2>/dev/null || true
    done >"/evidence/$1-processes.txt"
}
xdotool mousemove 329 116 click 1
for n in {1..60}; do
    if xdotool search --onlyvisible --name '^Skip Download$' >/dev/null; then break; fi
    sleep 1
done
xdotool search --onlyvisible --name '^Skip Download$' >/dev/null
xdotool search --onlyvisible --name '^Multirotor$' >/dev/null
record_state before
test ! -s /evidence/before-cache.txt
snapshot before
date -u +%FT%T.%NZ
echo 'Selecting Multirotor in the empty private cache.'
xdotool mousemove 670 580 click 1
for n in {1..75}; do
    if xdotool search --onlyvisible --name 'Failed to download the SITL image' >/dev/null; then break; fi
    if xdotool search --onlyvisible --name '^ERROR$' >/dev/null; then break; fi
    sleep 1
done
snapshot result
record_state result
date -u +%FT%T.%NZ
if xdotool search --onlyvisible --name '^OK$' >/dev/null; then
    ok=$(xdotool search --onlyvisible --name '^OK$' | tail -1)
    xdotool mousemove --window "$ok" 14 8 click 1
    sleep 2
    snapshot dismissed
fi
