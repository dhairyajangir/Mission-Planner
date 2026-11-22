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
for ((i=0;i<30;i++)); do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep 0.2
done
xdpyinfo >/evidence/display.txt
if [[ "${USE_COPTER:-0}" == 1 ]]; then
    sha256sum /sim/arducopter
    (cd /sim && exec ./arducopter --model +) > /evidence/copter.log 2>&1 &
    sitl_pid=$!
    /observer/partial_link >/evidence/link.log 2>&1 &
    observer_pid=$!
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
        printf '<Params_BG>true</Params_BG><UseMavFtpParams>false</UseMavFtpParams><AutoConnect>[]</AutoConnect><comport>TCP</comport></Config>\n'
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
MANUAL=1
wait_id() {
    local title="$1" found
    for ((i=0;i<150;i++)); do
        found=$(xdotool search --onlyvisible --name "$title" 2>/dev/null | tail -1) || true
        if [[ "$found" =~ ^[0-9]+$ ]]; then return 0; fi
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
wait_log() {
    for ((i=0;i<90;i++)); do
        if grep -Fq "$1" /evidence/release.log; then return 0; fi
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
act() {
    printf '%s click %s %s %s\n' "$(date -u +%FT%TZ)" "$1" "$2" "$3"
    xdotool mousemove "$1" "$2" click 1
    sleep 3
}
if [[ "${MANUAL:-0}" == 1 ]]; then
    wait_id '^TCP$'
    act 1140 122 connect
    wait_id '^remote host$'
    xdotool key ctrl+a
    xdotool type '127.0.0.1'
    xdotool key Return
    wait_id '^remote Port$'
    xdotool key ctrl+a
    xdotool type '5765'
    xdotool key Return
fi

wait_log 'Done open 1 1'
for ((n=0;n<75;n++)); do
    if grep -q 'forward PARAM_VALUE' /evidence/link.log; then break; fi
    sleep 1
done
snapshot connected
if grep -q 'forward PARAM_VALUE' /evidence/link.log; then
    act 207 116 setup
    sleep 8
    snapshot setup
    if grep -q 'InitialSetup' /evidence/release.log; then
        act 152 161 first-entry
        sleep 4
        snapshot first-entry
        wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigParamLoading Loading'
        for ((n=0;n<16;n++)); do
            if grep -q 'Get param 10 by 10' /evidence/release.log; then break; fi
            sleep 1
        done
        prior_lists=$(grep -c 'forward PARAM_REQUEST_LIST' /evidence/link.log || true)
        mark() {
            printf '%s %s %s\n' "$(date +%s%N)" "$1" "$(wc -c </evidence/release.log)" >>/evidence/events.txt
        }
        mark before-retry
        xdotool mousemove 545 370 click 1
        mark after-click
        for ((t=0;t<25;t++)); do
            if grep -q 'getParamList 1 1' /evidence/release.log && [[ "$(grep -c 'forward PARAM_REQUEST_LIST' /evidence/link.log)" -gt "$prior_lists" ]]; then break; fi
            sleep 0.25
        done
        mark foreground-check
        snapshot retry-progress
        mark before-gate
        touch /evidence/release-parameters
        mark after-gate
        for ((t=0;t<95;t++)); do
            if grep -q 'TotalReceived 1431 TotalReported 1431' /evidence/release.log; then break; fi
            sleep 1
        done
        mark settled
        sleep 4
        snapshot after-release
    fi
fi
mkdir -p /evidence/telemetry
find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \;
