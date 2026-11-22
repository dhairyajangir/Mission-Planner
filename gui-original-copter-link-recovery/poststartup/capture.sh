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
Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp > /evidence/xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for ((i=0;i<600;i++)); do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep 0.2
done
xdpyinfo >/evidence/display.txt
if [[ "${USE_COPTER:-0}" == 1 ]]; then
    sha256sum /sim/arducopter
    echo 'Waiting for stock application load before starting the simulator.'
fi
if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then
    xdotool keydown Shift_L
    echo 'Holding Shift during startup (built-in skip-plugin path).'
elif [[ "${SKIP_STARTUP_PLUGINS:-0}" == 2 ]]; then
    profile="$XDG_DATA_HOME/Mission Planner"
    mkdir -p "$profile"
    plugins=$(find /opt/mp/plugins -maxdepth 1 -type f \( -iname '*.cs' -o -iname '*.dll' \) -printf '%f\n' | tr '[:upper:]' '[:lower:]' | sort | paste -sd ';')
    {
        printf '<?xml version="1.0" encoding="utf-8"?>\n<Config><DisabledPlugins>%s</DisabledPlugins>\n' "$plugins"
        if [[ "${USE_COPTER:-0}" == 1 ]]; then
            printf '<fw_check>%s</fw_check><update_check>%s</update_check><beta_updates>false</beta_updates>\n' "$(date +%m/%d/%Y)" "$(date +%m/%d/%Y)"
        fi
        printf '<AutoConnect>[]</AutoConnect><comport>TCP</comport></Config>\n'
    } >"$profile/config.xml"
    cp "$profile/config.xml" /evidence/initial-user-config.xml
    echo 'Saved the exact test user profile as initial-user-config.xml.'
fi
mono MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" ${sitl_pid:+"$sitl_pid"} ${observer_pid:+"$observer_pid"} 2>/dev/null || true' EXIT
snapshot() {
    xwininfo -root -tree > "/evidence/windows-$1.txt"
    xwd -silent -root -out "/evidence/screen-$1.xwd"
}
if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then
    sleep 38
    xdotool keyup Shift_L
    echo 'Released Shift.'
elif [[ "${SKIP_STARTUP_PLUGINS:-0}" == 2 ]]; then
    for ((i=0;i<420;i++)); do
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
visible() { xdotool search --onlyvisible --name "$1" 2>/dev/null | tail -1; }
wait_visible() {
    for ((n=0;n<180;n++)); do
        if [[ -n "$(visible "$1" || true)" ]]; then return; fi
        kill -0 "$app_pid" || return 1
        sleep 1
    done
    snapshot blocked-window
    return 1
}
log_event() { printf '%s %s\n' "$(date -u +%s.%N)" "$*" >>/evidence/actions.log; }
take() { log_event "capture $1"; snapshot "$1"; }
toolbar() {
    log_event 'click connection toolbar'
    xdotool mousemove 1140 122 click 1
    xdotool mousemove 1240 750
}
answer() {
    wait_visible '^remote host$'
    xdotool key ctrl+a
    xdotool type '127.0.0.1'
    xdotool key Return
    wait_visible '^remote Port$'
    xdotool key ctrl+a
    xdotool type '5775'
    xdotool key Return
    log_event 'submitted private TCP endpoint'
}
wait_file_log() {
    local file="$1" text="$2" limit="$3"
    for ((n=0;n<limit;n++)); do
        if grep -Fq "$text" "$file" 2>/dev/null; then return; fi
        kill -0 "$app_pid" || return 1
        sleep 1
    done
    take blocked
    return 1
}
wait_file_log /evidence/release.log 'appload time' 360
    (cd /sim && exec ./arducopter --model +) > /evidence/copter.log 2>&1 &
    sitl_pid=$!
    /observer/relay >/evidence/link.log 2>&1 &
    observer_pid=$!
wait_visible '^TCP$'
toolbar
answer
wait_file_log /evidence/link.log 'GUI_SESSION 1' 180
wait_file_log /evidence/release.log 'Done 0 15968' 300
sleep 8
take healthy
# Require an independent disarmed heartbeat check before the one interruption.
touch /evidence/ready-for-check
for ((n=0;n<180;n++)); do [[ -f /evidence/disarmed-confirmed ]] && break; sleep 1; done
[[ -f /evidence/disarmed-confirmed ]]
touch /evidence/pause
wait_file_log /evidence/link.log 'WITHHOLD 1' 15
sleep 14
take stale
touch /evidence/drop
wait_file_log /evidence/link.log 'CLOSE_GUI 1' 15
sleep 6
take closed
touch /evidence/restore
wait_file_log /evidence/link.log 'ENABLE_NEW_GUI 2' 15
sleep 10
if ! grep -Fq 'GUI_SESSION 2' /evidence/link.log; then
    toolbar
    for ((n=0;n<10;n++)); do
        if [[ -n "$(visible '^remote host$' || true)" ]] || grep -Fq 'GUI_SESSION 2' /evidence/link.log; then break; fi
        sleep 1
    done
    if ! grep -Fq 'GUI_SESSION 2' /evidence/link.log; then
        if [[ -z "$(visible '^remote host$' || true)" ]]; then
            take after-first-click
            toolbar
        fi
        answer
    fi
fi
wait_file_log /evidence/link.log 'GUI_SESSION 2' 180
sleep 15
take restored
sleep 5
take confirmed
touch /evidence/finish
wait "$observer_pid"

