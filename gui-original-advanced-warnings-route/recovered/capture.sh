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
mono MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" 2>/dev/null || true' EXIT
snapshot() {
    xwininfo -root -tree > "/evidence/windows-$1.txt"
    xwd -silent -root -out "/evidence/screen-$1.xwd"
}
if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then
    sleep 38
    xdotool keyup Shift_L
    echo 'Released Shift.'
elif [[ "${SKIP_STARTUP_PLUGINS:-0}" == 2 ]]; then
    for ((i=0;i<100;i++)); do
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
wait_log() {
    for ((i=0;i<120;i++)); do
        grep -Fq "$1" /evidence/release.log && return 0
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
find_named() {
    local depth="$1" pattern="$2"
    for ((i=0;i<40;i++)); do
        found=$(xdotool search --onlyvisible --maxdepth "$depth" --name "$pattern" | head -1) || :
        [[ "$found" =~ ^[0-9]+$ ]] && return 0
        sleep 1
    done
    snapshot missing-control
    return 1
}
wait_log 'appload time'
echo "$(date -u +%FT%TZ) click SETUP"
xdotool mousemove 207 116 click 1
wait_log 'Open MissionPlanner.GCSViews.InitialSetup'
sleep 8
snapshot setup
find_named 20 '^>> Advanced$'
echo "$(date -u +%FT%TZ) click Advanced $found"
xdotool mousemove --window "$found" 42 12 click 1
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced Advanced'
sleep 7
xdotool mousemove 1248 765
snapshot advanced
find_named 20 '^Warning Manager$'
echo "$(date -u +%FT%TZ) click Warning Manager $found"
xdotool mousemove --window "$found" 35 10 click 1
find_named 1 '^Warning Manager$'
window="$found"
observe_window() {
    local label="$1"
    snapshot "$label"
    xwininfo -id "$window" > "/evidence/manager-$label.txt"
    cp /tmp/fb/Xvfb_screen0 "/evidence/framebuffer-$label.xwd"
    xwd -silent -id "$window" -out "/evidence/client-$label.xwd"
}
xdotool mousemove 1248 765
sleep 9
observe_window opened
xdotool windowraise "$window" windowfocus "$window" windowmove "$window" 140 120 windowsize "$window" 930 300
echo "$(date -u +%FT%TZ) raised focused moved resized $window"
sleep 14
observe_window settled
date -u
