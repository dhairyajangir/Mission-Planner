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
sha256sum /evidence/control.tlog /evidence/damaged.tlog
for ((step=1;step<=64;step++)); do
    for ((poll=0;poll<600;poll++)); do
        [[ -s "/evidence/action-$step" ]] && break
        kill -0 "$app_pid" 2>/dev/null || exit 2
        sleep 1
    done
    [[ -s "/evidence/action-$step" ]] || break
    read -r action x y label < "/evidence/action-$step"
    [[ "$label" =~ ^[a-z0-9-]+$ && "$x" =~ ^[0-9]+$ && "$y" =~ ^[0-9]+$ ]]
    echo "$(date -u +%FT%TZ) $step $action $x $y $label"
    case "$action" in
        done) break ;;
        click) xdotool mousemove "$x" "$y" click 1 ;;
        repeat) xdotool mousemove "$x" "$y" click --repeat 8 1 ;;
        double) xdotool mousemove "$x" "$y" click --repeat 2 1 ;;
        filename) xdotool key ctrl+a; xdotool type '/evidence/control.tlog' ;;
        damaged-file) xdotool key ctrl+a; xdotool type '/evidence/damaged.tlog' ;;
        enter) xdotool key Return ;;
        right) xdotool key Right ;;
        home) xdotool key Home ;;
        down) xdotool key Down ;;
        up) xdotool key Up ;;
        gps) xdotool type 'GPS' ;;
        space) xdotool key space ;;
        wheel) xdotool mousemove "$x" "$y" click --repeat 3 5 ;;
        end) xdotool key ctrl+End ;;
        tail-drag)
            xdotool mousemove "$x" "$y" mousedown 1 sleep 0.2 mousemove "$x" 655 sleep 0.5 mouseup 1 ;;
        observe) true ;;
        *) exit 2 ;;
    esac
    sleep 2
    snapshot "$label"
done
