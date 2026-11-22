#!/usr/bin/env bash
set -euo pipefail
exec >/evidence/actions.log 2>&1
date -u
cat /proc/net/dev
[[ ! -e /init && ! -e /mnt/c && ! -e /mnt/e ]]
mkdir -p /tmp/.X11-unix; chmod 1777 /tmp/.X11-unix
mkdir /evidence/fb
Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp -fbdir /evidence/fb >/evidence/xvfb.log 2>&1 &
trap 'kill "$!" 2>/dev/null || true' EXIT
for n in {1..30}; do if xdpyinfo >/dev/null 2>&1; then break; fi; sleep 1; done
wine=/usr/lib/wine/wine64
"$wine" --version
timeout 360 "$wine" wineboot.exe --init >/evidence/wineboot.log 2>&1
for dir in /prefix/drive_c/users/*; do
    mkdir -p "$dir/Documents/Mission Planner"
    cp /cache/profile.xml "$dir/Documents/Mission Planner/config.xml"
done
"$wine" /opt/mp/MissionPlanner.exe >/evidence/release.log 2>&1 &
app=$!
for n in {1..120}; do
    if grep -Fqi 'appload time' /evidence/release.log; then break; fi
    kill -0 "$app"
    sleep 1
done
snapshot() {
    xwininfo -root -tree > "/evidence/$1.tree"
    cp /evidence/fb/Xvfb_screen0 "/evidence/$1.tmp"
    mv "/evidence/$1.tmp" "/evidence/$1.xwd"
}
sleep 2
snapshot startup
for n in {1..60}; do
    for t in {1..600}; do
        [[ -f /cache/step-$n ]] && break
        kill -0 "$app"; sleep 1
    done
    read -r action label x y </cache/step-$n
    y=${y%$'\r'}
    [[ "$label" =~ ^[a-z0-9-]+$ ]]
    echo "$(date -u +%FT%TZ) $action $label $x $y"
    case "$action" in
        click|right|hover)
            [[ "$x" =~ ^[0-9]+$ && "$x" -lt 1280 && "$y" =~ ^[0-9]+$ && "$y" -lt 800 ]]
            xdotool mousemove "$x" "$y"
            if [[ "$action" == click ]]; then xdotool click 1; fi
            if [[ "$action" == right ]]; then xdotool click 3; fi;;
        choose-point|choose-empty)
            xdotool key ctrl+a
            if [[ "$action" == choose-point ]]; then
                xdotool type 'Z:\cache\point.gpkg'
            else
                xdotool type 'Z:\cache\empty.gpkg'
            fi;;
        enter) xdotool key Return;;
        escape) xdotool key Escape;;
        snap) :;;
        done) break;;
        *) exit 9;;
    esac
    sleep 2
    snapshot "$label"
done
