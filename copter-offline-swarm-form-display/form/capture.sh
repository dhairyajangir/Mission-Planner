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
for ((i=0;i<180;i++)); do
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
    printf '<?xml version="1.0" encoding="utf-8"?>\n<Config><DisabledPlugins>%s</DisabledPlugins><AutoConnect>[]</AutoConnect></Config>\n' "$plugins" >"$profile/config.xml"
    cp "$profile/config.xml" /evidence/initial-user-config.xml
    echo 'Preloaded only DisabledPlugins in the fresh guest profile.'
fi
mono --interp --trace=M:MissionPlanner.temp:BUT_swarm_Click,T:MissionPlanner.Swarm.FormationControl MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" 2>/dev/null || true' EXIT
snapshot() {
    for attempt in {1..6}; do xwininfo -root -tree > "/evidence/windows-$1.txt" && break; sleep 1; done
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
    local name="$1" candidate
    for ((i=0;i<60;i++)); do
        candidate=$(xdotool search --onlyvisible --name "$name" 2>/dev/null | head -1 || true)
        if [[ -n "$candidate" ]]; then printf '%s' "$candidate"; return 0; fi
        kill -0 "$app_pid" || return 1
        sleep 0.5
    done
    return 1
}
sockets() {
    for file in tcp tcp6 udp udp6; do
        printf '\n%s\n' "$file"
        cat "/proc/net/$file"
    done > "/evidence/sockets-$1.txt"
}
grep -Fq 'appload time' /evidence/release.log
main=$(xdotool search --onlyvisible --maxdepth 1 --name '^Mission Planner' | head -1)
xdotool windowfocus "$main"
echo "$(date -u +%FT%TZ) open local tools"
xdotool key --clearmodifiers ctrl+f
button=$(wait_window '^Swarm$')
tools=$(wait_window '^temp$')
xdotool windowraise "$tools"
xdotool windowfocus "$tools"
sleep 6
xdotool mousemove --window "$button" 40 6
xdotool getmouselocation --shell > /evidence/pointer-entry.txt
echo "expected tools window $tools" >> /evidence/pointer-entry.txt
snapshot tools
sockets tools
xwininfo -id "$button" >/evidence/entry.txt
echo "$(date -u +%FT%TZ) click empty form menu entry"
xdotool mousemove --window "$button" 40 6 click 1
if ! form=$(wait_window '^Control$'); then snapshot after-entry; exit 1; fi
xdotool windowraise "$form"
xdotool windowfocus "$form"
xdotool mousemove 1200 740
sleep 3
xwininfo -id "$form" >/evidence/form.txt
xwininfo -id "$form" -tree >/evidence/form-tree.txt
snapshot form
xwd -silent -root -out /evidence/root-form.xwd
sockets form
echo "$(date -u +%FT%TZ) close standalone form"
xdotool windowfocus "$form"
xdotool key --clearmodifiers alt+F4
sleep 2
if xdotool search --onlyvisible --name '^Control$' >/dev/null 2>&1; then
    echo 'Send standard WM_DELETE_WINDOW to the named standalone form.'
    xprop -id "$form" WM_PROTOCOLS > /evidence/form-protocols.txt
    grep -q 'WM_DELETE_WINDOW' /evidence/form-protocols.txt
    mcs -out:/tmp/CloseWindow.exe /evidence/CloseWindow.cs
    mono /tmp/CloseWindow.exe "$form"
fi
for ((i=0;i<20;i++)); do
    if ! xdotool search --onlyvisible --name '^Control$' >/dev/null 2>&1; then break; fi
    sleep 0.4
done
if xdotool search --onlyvisible --name '^Control$' >/dev/null 2>&1; then snapshot close-pending; exit 1; fi
xdotool windowraise "$tools"
xdotool windowfocus "$tools"
sleep 2
snapshot back
sockets back
test "$(wait_window '^Swarm$')" == "$button"
kill -0 "$app_pid"
find "$HOME" -name '*.tlog' -type f > /evidence/telemetry-files.txt
echo "$(date -u +%FT%TZ) returned to original tools menu"
