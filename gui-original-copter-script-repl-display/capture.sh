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
if [[ "${USE_COPTER:-0}" == 1 ]]; then
    sha256sum /sim/arducopter
    (cd /sim && exec ./arducopter --model +) > /evidence/copter.log 2>&1 &
    sitl_pid=$!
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
            printf '<AutoConnect>[{"Label":"Mavlink sitl port","Enabled":true,"Port":5760,"Protocol":"Tcp","Format":"MAVLink","Direction":"Outbound","ConfigString":"127.0.0.1"}]</AutoConnect>\n'
            printf '<fw_check>%s</fw_check><update_check>%s</update_check><beta_updates>false</beta_updates>\n' "$(date +%m/%d/%Y)" "$(date +%m/%d/%Y)"
        fi
        printf '</Config>\n'
    } >"$profile/config.xml"
    cp "$profile/config.xml" /evidence/initial-user-config.xml
    echo 'Saved the exact test user profile as initial-user-config.xml.'
fi
mono --interp --debug --trace=M:MissionPlanner.Controls.BackstageView.BackstageView:ActivatePage,M:MissionPlanner.Controls.BackstageView.BackstageViewButton:set_IsSelected,M:MissionPlanner.Controls.BackstageView.BackstageViewButton:OnPaint,M:MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced:Activate,M:MissionPlanner.GCSViews.ConfigurationView.ConfigREPL:Activate,M:MissionPlanner.GCSViews.ConfigurationView.ConfigREPL:Deactivate,M:MissionPlanner.ArduPilot.AP_REPL:Start,M:MissionPlanner.ArduPilot.AP_REPL:Stop MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" ${sitl_pid:+"$sitl_pid"} ${observer_pid:+"$observer_pid"} 2>/dev/null || true' EXIT
snapshot() {
    for attempt in {1..6}; do xwininfo -root -tree > "/evidence/windows-$1.txt" && break; sleep 1; done
    cp /tmp/framebuffer/Xvfb_screen0 "/evidence/screen-$1.xwd"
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
wait_log() {
    for ((n=0;n<150;n++)); do
        grep -Fq "$1" /evidence/release.log && return 0
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
find_named() {
    for ((n=0;n<200;n++)); do
        found=$(xdotool search --onlyvisible --maxdepth 25 --name "$1" | head -1) || :
        [[ "$found" =~ ^[0-9]+$ ]] && return 0
        sleep 1
    done
    snapshot missing-menu
    return 1
}
paired() {
    snapshot "$1"
    xwd -silent -root -out "/evidence/root-$1.xwd"
}
retain_log() {
    mkdir -p /evidence/telemetry
    find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \;
    cp /evidence/release.log /evidence/before-termination.log
}
wait_log 'appload time'
find_named '^TCP5760-1-QUADROTOR$'
wait_log 'MAVFtp - Done '
main=
for candidate in $(xdotool search --onlyvisible --maxdepth 1 --name '^Mission Planner 1'); do
    if xwininfo -id "$candidate" | grep -Eq 'Width: 1[0-9]{3}'; then main="$candidate"; break; fi
done
test -n "$main"
for ((n=0;n<120;n++)); do
    if ! xdotool search --onlyvisible --name '^Getting Params' >/dev/null; then break; fi
    sleep 1
done
if xdotool search --onlyvisible --name '^Getting Params' >/dev/null; then snapshot connection-modal; exit 1; fi
xdotool windowfocus "$main"
sleep 8
snapshot connected
echo "$(date -u +%FT%TZ) click SETUP"
xdotool mousemove 207 116 click 1
wait_log 'Open MissionPlanner.GCSViews.InitialSetup'
wait_log 'TotalReceived 1431 TotalReported 1431'
find_named '^>> Advanced$'
echo "$(date -u +%FT%TZ) click Advanced menu $found"
xdotool mousemove --window "$found" 42 12 click 1
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced Advanced'
sleep 8
xdotool mousemove 1248 765
paired advanced
find_named '^[[:space:]]*Script REPL$'
echo "$(date -u +%FT%TZ) click Script REPL menu $found"
xdotool mousemove --window "$found" 44 12 click 1
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigREPL Script REPL'
xdotool mousemove 1248 765
sleep 12
paired repl
sleep 48
paired settled
echo "$(date -u +%FT%TZ) capture with REPL selected before termination"
retain_log
