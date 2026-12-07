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
    printf '<?xml version="1.0" encoding="utf-8"?>\n<Config><DisabledPlugins>%s</DisabledPlugins><tabcontrolactions>tabScripts</tabcontrolactions></Config>\n' "$plugins" >"$profile/config.xml"
    cp "$profile/config.xml" /evidence/initial-user-config.xml
    echo 'Preloaded only DisabledPlugins in the fresh guest profile.'
fi
mono --interp --trace=M:MissionPlanner.Script:runScript,M:MissionPlanner.MsgBox.CustomMessageBox:Show,M:CustomMessageBox:Show MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" 2>/dev/null || true' EXIT
snapshot() {
    xwininfo -root -tree > "/evidence/windows-$1.txt"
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
wait_window() {
    local target="$1" xid
    for ((tick=0; tick<60; tick++)); do
        xid=$(xdotool search --onlyvisible --name "$target" 2>/dev/null | head -1 || true)
        if [[ -n "$xid" ]]; then printf '%s' "$xid"; return 0; fi
        kill -0 "$app_pid" || return 1
        sleep 1
    done
    return 1
}
grep -Fq 'appload time' /evidence/release.log
main=$(wait_window '^Mission Planner')
xdotool windowfocus "$main"
select=$(wait_window '^Select Script$')
echo 'Opened DATA with the Scripts tab in its saved tab list'
snapshot scripts
xdotool mousemove --window "$select" 18 8 click 1
wait_window '^Open' >/dev/null
echo 'Opened script picker'
sleep 2
snapshot picker
xdotool type --clearmodifiers /opt/mp/Scripts/datetime.py
xdotool key --clearmodifiers Return
wait_window 'Selected Script: .*datetime.py$' >/dev/null
sleep 3
snapshot selected
# This shipped file only refers to the time and prints text. Pin its actual bytes before running.
sha256sum -c <<< 'd6654fcdf1521802d75cd596df2c7285d22e427d2e1356dc265d416e3006221c  /opt/mp/Scripts/datetime.py'
button=$(wait_window '^Run Script$')
xdotool mousemove --window "$button" 20 8 click 1
echo 'Clicked Run Script once with stock datetime.py selected'
sleep 12
snapshot result
sleep 10
snapshot settled
