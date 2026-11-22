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
# Copy the disposable Xvfb framebuffer directly while the setup tree changes.
snapshot() {
    local name="$1"
    xwininfo -root -tree > "/evidence/windows-$name.txt"
    cp /tmp/fb/Xvfb_screen0 "/evidence/screen-$name.xwd"
}
wait_page() {
    local wanted="$1"
    for ((try=0;try<45;try++)); do
        grep -Fq "$wanted" /evidence/release.log && return 0
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
click_navigation() {
    local pattern="$1" label="$2" window
    window=$(xdotool search --onlyvisible --maxdepth 20 --name "$pattern" | head -1)
    [[ "$window" =~ ^[0-9]+$ ]]
    echo "$(date -u +%FT%TZ) click sidebar $label"
    xdotool mousemove --window "$window" 51 13 click 1
    xdotool mousemove 1248 765
}
wait_page 'appload time'
echo "$(date -u +%FT%TZ) click SETUP"
xdotool mousemove 207 116 click 1
wait_page 'Open MissionPlanner.GCSViews.InitialSetup'
sleep 4
snapshot setup
click_navigation '^Secure$' Secure
wait_page 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigSecureAP Secure'
sleep 4
snapshot secure
sleep 6
snapshot secure-settled
date -u
