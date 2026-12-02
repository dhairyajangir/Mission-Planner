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
for ((i=0;i<600;i++)); do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep 0.2
done
xdpyinfo >/evidence/display.txt
if [[ "${USE_COPTER:-0}" == 1 ]]; then
    sha256sum /sim/arducopter
    (cd /sim && exec ./arducopter --model +) > /evidence/copter.log 2>&1 &
    sitl_pid=$!
    /observer/relay >/evidence/link.log 2>&1 &
    observer_pid=$!
    for ((i=0;i<100;i++)); do grep -Fq "LISTEN 0" /evidence/link.log && break; sleep 0.1; done
    grep -Fq "LISTEN 0" /evidence/link.log || exit 2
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
            printf '<AutoConnect>[{"Label":"Mavlink sitl port","Enabled":true,"Port":5775,"Protocol":"Tcp","Format":"MAVLink","Direction":"Outbound","ConfigString":"127.0.0.1"}]</AutoConnect>\n'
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
}
submit_dialog() {
    local title="$1" value="$2" label="$3" modal='' field='' ok='' tree='' line=''
    for ((n=0;n<120;n++)); do
        tree=$(xwininfo -root -tree 2>/dev/null) || true
        while IFS= read -r line; do
            if [[ "$line" == *"\"$title\":"* ]]; then read -r modal _ <<<"$line"; break; fi
        done <<<"$tree"
        if [[ -n "$modal" ]]; then
            tree=$(xwininfo -id "$modal" -tree 2>/dev/null) || true
            while IFS= read -r line; do
                if [[ "$line" =~ \"[0-9.]+\": ]]; then read -r field _ <<<"$line"; fi
                if [[ "$line" == *'"OK":'* ]]; then read -r ok _ <<<"$line"; fi
            done <<<"$tree"
            if [[ -n "$field" && -n "$ok" ]]; then break; fi
        fi
        sleep 1
    done
    if [[ -z "$field" || -z "$ok" ]]; then take "missing-$label"; return 1; fi
    log_event "$label dialog=$modal field=$field ok=$ok"
    xdotool windowfocus --sync "$modal"
    xdotool mousemove --window "$field" 20 6 click 1
    xdotool key ctrl+a
    xdotool type --clearmodifiers "$value"
    sleep 1
    take "$label-input"
    xdotool mousemove --window "$ok" 37 11 click 1
    sleep 1
}
answer() {
    submit_dialog 'remote host' '127.0.0.1' "host-$((++connection_index))"
    submit_dialog 'remote Port' '5775' "port-$connection_index"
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
connection_index=0
wait_file_log /evidence/link.log 'GUI_SESSION 1' 180
wait_file_log /evidence/release.log 'Done 0 15968' 300
sleep 7
for ((n=0;n<90;n++)); do
    snapshot candidate
    touch /evidence/ready-for-check
    [[ -f /evidence/disarmed-confirmed ]] && break
    sleep 2
done
[[ -f /evidence/disarmed-confirmed ]] || exit 2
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
log_event 'start passive reconnect window'
sleep 30
take passive-30
sleep 30
take passive-60
sleep 15
take passive-75
log_event 'end passive reconnect window'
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

