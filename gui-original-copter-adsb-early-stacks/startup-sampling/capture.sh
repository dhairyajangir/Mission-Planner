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
mcs -r:Mono.Debugger.Soft -out:/tmp/Reader.exe /evidence/Reader.cs
mono --interp --debug --debugger-agent=transport=dt_socket,address=127.0.0.1:55873,server=y,suspend=y --trace=M:MissionPlanner.Controls.BackstageView.BackstageView:ActivatePage,M:MissionPlanner.Controls.BackstageView.BackstageViewButton:set_IsSelected,M:MissionPlanner.Controls.BackstageView.BackstageViewButton:OnPaint,M:MissionPlanner.GCSViews.ConfigurationView.ConfigMandatory:Activate,M:MissionPlanner.GCSViews.ConfigurationView.ConfigADSB:Activate,M:MissionPlanner.GCSViews.ConfigurationView.ConfigADSB:BindParamList,M:MissionPlanner.Controls.BackstageView.BackstageView:lnkButton_DoubleClick MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
timeout 480 mono /tmp/Reader.exe > /evidence/stacks.tsv 2>&1 &
reader_pid=$!
trap 'kill "$app_pid" "$display_pid" ${sitl_pid:+"$sitl_pid"} ${observer_pid:+"$observer_pid"} 2>/dev/null || true' EXIT
snapshot() {
    for attempt in {1..6}; do xwininfo -root -tree > "/evidence/windows-$1.txt" && break; sleep 1; done
    cp /tmp/framebuffer/Xvfb_screen0 "/evidence/screen-$1.xwd"
}
(
    for ((n=0;n<120;n++)); do
        if grep -Fq 'start AutoConnect' /evidence/release.log; then break; fi
        sleep 1
    done
    grep -Fq 'start AutoConnect' /evidence/release.log || exit 1
    for phase in startup-early startup-later; do
        sleep 12
        date -u +%FT%T.%NZ > "/evidence/request-$phase"
        xwininfo -root -tree > "/evidence/windows-$phase.txt" || true
        cp /tmp/framebuffer/Xvfb_screen0 "/evidence/screen-$phase.xwd"
        echo "$(date -u +%FT%T.%NZ) requested $phase"
    done
) &
if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then
    sleep 38
    xdotool keyup Shift_L
    echo 'Released Shift.'
elif [[ "${SKIP_STARTUP_PLUGINS:-0}" == 2 ]]; then
    for ((i=0;i<120;i++)); do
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
sample_main() {
    local stage="$1" task="/proc/$app_pid/task/$app_pid" sample rest busy queued slices
    local fields uptime idle chan
    echo -e 'sample\tuptime_s\tstate\tutime_ticks\tstime_ticks\tstart_ticks\twchan\truntime_ns\trunqueue_ns\tslices' > "/evidence/samples-$stage.tsv"
    for ((sample=0; sample<32; sample++)); do
        read -r uptime idle < /proc/uptime
        rest=$(cat "$task/stat")
        read -ra fields <<< "${rest##*) }"
        read -r busy queued slices < "$task/schedstat"
        chan=$(cat "$task/wchan")
        printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$sample" "$uptime" "${fields[0]}" "${fields[11]}" "${fields[12]}" "${fields[19]}" "$chan" "$busy" "$queued" "$slices" >> "/evidence/samples-$stage.tsv"
        sleep 0.15
    done
}
wait_log() {
    for ((i=0;i<160;i++)); do
        grep -Fq "$1" /evidence/release.log && return 0
        kill -0 "$app_pid" || return 1
        sleep 1
    done
    return 1
}
retain_log() {
    mkdir -p /evidence/telemetry
    find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \;
}
one() {
    xdotool search --onlyvisible --name "$1" | head -1
}
client() {
    local label="$1" xid="$2"
    if [[ -n "$xid" ]]; then
        xwininfo -id "$xid" > "/evidence/geometry-$label.txt"
        xwd -silent -id "$xid" -out "/evidence/client-$label.xwd" || echo "xwd failed for $label"
    fi
}
capture_adsb() {
    local label="$1"
    snapshot "$label"
    xwd -silent -root -out "/evidence/root-$label.xwd" || echo "root xwd unavailable"
    client "flightid-$label" "$(one '^Flight Identification:$' || true)"
    client "registration-$label" "$(one '^Aircraft Registration$' || true)"
    client "type-$label" "$(one '^ADSB Type' || true)"
}
wait_log 'appload time'
for ((i=0;i<180;i++)); do
    main=$(one 'Mission Planner.*ArduCopter' || true)
    [[ -n "$main" ]] && break
    sleep 1
done
test -n "$main"
sleep 8
xdotool mousemove 207 116 click 1
wait_log 'TotalReceived 1431 TotalReported 1431'
sleep 5
xdotool mousemove 159 193 click 1
sleep 5
xdotool mousemove 1230 750
snapshot mandatory
client mandatory-menu "$(one '>> Mandatory Hardware' || true)"
xwd -silent -root -out /evidence/root-mandatory.xwd || echo 'reference root xwd unavailable'
{ 
    echo "app_pid=$app_pid"
    echo "clk_tck=$(getconf CLK_TCK)"
    grep -E '^(Name|Pid|Tgid|Threads|voluntary_ctxt_switches|nonvoluntary_ctxt_switches):' "/proc/$app_pid/task/$app_pid/status"
    tr '\0' ' ' < "/proc/$app_pid/cmdline"
    echo
} > /evidence/thread-identity.txt
touch /evidence/request-mandatory
echo "$(date -u +%FT%TZ) begin Mandatory samples"
sample_main mandatory
echo "$(date -u +%FT%TZ) end Mandatory samples"
echo "$(date -u +%FT%TZ) click ADSB"
click_second=$SECONDS
xdotool mousemove 154 552 click 1
sample_main transition
wait_log 'ConfigADSB ADSB'
xdotool mousemove 1230 750
for delay in 15 45 90; do
    while (( SECONDS < click_second + delay )); do sleep 1; done
    echo "$(date -u +%FT%TZ) capture ADSB $delay seconds; elapsed=$((SECONDS-click_second))"
    touch "/evidence/request-adsb-$delay"
    snapshot "adsb-$delay"
    xwd -silent -root -out "/evidence/root-adsb-$delay.xwd"
    sample_main "adsb-$delay"
done
retain_log

wait "$reader_pid"
