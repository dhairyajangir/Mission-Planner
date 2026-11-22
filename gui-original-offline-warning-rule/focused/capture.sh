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
wait_for_log() {
    local pattern="$1" file="$2"
    for ((n=0;n<110;n++)); do
        grep -Fq "$pattern" "$file" && return 0
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
named() {
    local depth="$1" pattern="$2"
    for ((n=0;n<35;n++)); do
        found=$(xdotool search --onlyvisible --maxdepth "$depth" --name "$pattern" | head -1) || :
        [[ "$found" =~ ^[0-9]+$ ]] && return 0
        sleep 1
    done
    snapshot missing-control
    return 1
}
open_manager() {
    local stage="$1" logfile="$2"
    wait_for_log 'appload time' "$logfile"
    sleep 4
    named 1 '^Mission Planner 1'
    local main="$found"
    xdotool windowraise "$main" windowfocus "$main"
    for ((attempt=1;attempt<=3;attempt++)); do
        echo "$stage click SETUP $attempt"
        xdotool mousemove --window "$main" 121 26
        sleep 0.3
        xdotool mousedown 1
        sleep 0.15
        xdotool mouseup 1
        sleep 5
        grep -Fq 'Open MissionPlanner.GCSViews.InitialSetup' "$logfile" && break
    done
    wait_for_log 'Open MissionPlanner.GCSViews.InitialSetup' "$logfile"
    sleep 5
    named 20 '^>> Advanced$'
    echo "$stage click Advanced"
    xdotool mousemove --window "$found" 42 12 click 1
    wait_for_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced Advanced' "$logfile"
    sleep 5
    named 20 '^Warning Manager$'
    echo "$stage click Warning Manager"
    xdotool mousemove --window "$found" 35 10 click 1
    named 1 '^Warning Manager$'
    window="$found"
    xdotool mousemove 1248 765
    sleep 6
}
manager_snapshot() {
    local label="$1"
    snapshot "$label"
    xwininfo -id "$window" -tree > "/evidence/manager-$label.txt"
    xwd -silent -id "$window" -out "/evidence/client-$label.xwd"
}
warnings_file() {
    find "$HOME" -type f -iname warnings.xml -print
}
echo "first PID $app_pid"
open_manager first /evidence/release.log
manager_snapshot empty
before=$(warnings_file)
[[ -z "$before" ]] || { cp "$before" /evidence/warnings-before.xml; }
echo "first baseline: ${before:-absent}"
echo 'first click add'
xdotool mousemove --window "$window" 51 24 click 1
sleep 4
manager_snapshot added
echo 'first edit message'
xdotool mousemove --window "$window" 548 68 click 1
xdotool key ctrl+a
xdotool type --clearmodifiers 'Offline rule test'
sleep 2
xdotool mousemove 1248 765
manager_snapshot edited
echo 'first click save'
xdotool mousemove --window "$window" 130 24 click 1
xdotool mousemove 1248 765
sleep 4
manager_snapshot saved
saved=$(warnings_file)
[[ -n "$saved" && -f "$saved" ]]
cp "$saved" /evidence/warnings-saved.xml
echo "saved file $saved"
kill -TERM "$app_pid"
wait "$app_pid" || true
echo 'first process exited'
mono MissionPlanner.exe >/evidence/release-second.log 2>&1 &
app_pid=$!
echo "second PID $app_pid"
open_manager second /evidence/release-second.log
manager_snapshot reopened
cp "$saved" /evidence/warnings-reopened.xml
sleep 6
manager_snapshot settled
date -u
