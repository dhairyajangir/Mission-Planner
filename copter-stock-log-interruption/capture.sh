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
    mkdir -p /sim/logs
    cp /tmp/copied-log.bin /sim/logs/00000001.BIN
    printf '1\r\n' > /sim/logs/LASTLOG.TXT
    sha256sum /sim/logs/00000001.BIN
    (cd /sim && exec ./arducopter --model quad --home=-35.363261,149.165230,584,0) > /evidence/copter.log 2>&1 &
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
mono --interp MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" ${sitl_pid:+"$sitl_pid"} ${observer_pid:+"$observer_pid"} 2>/dev/null || true' EXIT
mission_read() {
    exec 7<>/dev/tcp/127.0.0.1/5762
    timeout 16 cat <&7 >/evidence/independent.bin &
    listen_pid=$!
    sleep 1
    for name in list item0 item1 ack; do
        cat "/observer/request-$name.bin" >&7
        sleep 2
    done
    wait "$listen_pid" || [[ $? == 124 ]]
    exec 7>&-
}
snapshot() {
    xwininfo -root -tree > "/evidence/windows-$1.txt" || true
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
# An operator reads each captured screen before specifying the next point.
for ((step=1;step<=40;step++)); do
    for ((poll=0;poll<360;poll++)); do
        [[ -e "/evidence/action-$step" ]] && break
        kill -0 "$app_pid" 2>/dev/null || exit 2
        sleep 1
    done
    [[ -e "/evidence/action-$step" ]] || break
    read -r x y label < "/evidence/action-$step"
    [[ "$x" != done ]] || break
    if [[ "$label" == tabs ]]; then
        xdotool mousemove 376 385 click --repeat 20 --delay 80 1
        snapshot tabs
        continue
    fi
    if [[ "$label" == start-and-interrupt ]]; then
        printf '%s: starting download via click (%s,%s)\n' "$(date -u +%FT%TZ)" "$x" "$y"
        xdotool mousemove "$x" "$y" click 1
        sleep 1
        snapshot before-interruption
        printf '%s: stopping the fixture Copter\n' "$(date -u +%FT%TZ)"
        kill -TERM "$sitl_pid"
        wait "$sitl_pid" || true
        sleep 6
        snapshot start-and-interrupt
        continue
    fi
    if [[ "$x" == 1280 && "$label" == interrupted ]]; then
        printf '%s: stopping the fixture Copter\n' "$(date -u +%FT%TZ)"
        kill -TERM "$sitl_pid"
        wait "$sitl_pid" || true
        sleep 8
        snapshot interrupted
        continue
    fi
    [[ "$x" =~ ^[0-9]{1,4}$ && "$y" =~ ^[0-9]{1,3}$ && "$label" =~ ^[a-z0-9-]+$ && "$x" -lt 1280 && "$y" -lt 800 ]]
    printf '%s: click (%s,%s) label %s\n' "$(date -u +%FT%TZ)" "$x" "$y" "$label"
    xdotool mousemove "$x" "$y" click 1
    sleep 4
    if [[ "$label" == independent ]]; then mission_read; fi
    snapshot "$label"
done
if [[ "${USE_COPTER:-0}" == 1 ]]; then
    mkdir -p /evidence/telemetry
    find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \;
fi
ls -a "$HOME"
