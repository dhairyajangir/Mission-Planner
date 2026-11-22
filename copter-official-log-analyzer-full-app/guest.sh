#!/usr/bin/env bash
set -euo pipefail
exec >/evidence/observation.log 2>&1
date -u
cat /proc/net/dev
[[ ! -e /init && ! -e /mnt/c && ! -e /mnt/e && ! -e /evidence/copter.log.xml ]]
sha256sum /evidence/copter.log /cache/runner.exe
mkdir -p /tmp/.X11-unix; chmod 1777 /tmp/.X11-unix
mkdir /evidence/framebuffer
Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp -fbdir /evidence/framebuffer >/evidence/xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for n in {1..30}; do if xdpyinfo >/dev/null 2>&1; then break; fi; sleep 1; done
wine=/usr/lib/wine/wine64
"$wine" --version
snapshot() {
    xwininfo -root -tree >"/evidence/windows-$1.txt"
    xwd -silent -root -out "/evidence/screen-$1.xwd"
}
timeout 300 "$wine" wineboot.exe --init >/evidence/wineboot.log 2>&1 &
boot_pid=$!
for tick in {1..300}; do
    kill -0 "$boot_pid" 2>/dev/null || break
    case "$tick" in 45|100|200|290) snapshot "bootstrap-$tick";; esac
    sleep 1
done
wait "$boot_pid"
ls /prefix/drive_c/users
for dir in /prefix/drive_c/users/*; do
    [[ -d "$dir/Documents" ]] || mkdir -p "$dir/Documents"
    mkdir -p "$dir/Documents/Mission Planner/LogAnalyzer"
    cp -a /cache/. "$dir/Documents/Mission Planner/LogAnalyzer/"
    cp /evidence/initial-user-config.xml "$dir/Documents/Mission Planner/config.xml"
done
mkdir -p '/prefix/drive_c/ProgramData/Mission Planner/LogAnalyzer'
cp -a /cache/. '/prefix/drive_c/ProgramData/Mission Planner/LogAnalyzer/'
echo 'Before start: clean XML path'
"$wine" /opt/mp/MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
for n in {1..90}; do
    if grep -Fiq 'appload time' /evidence/release.log; then break; fi
    if ! kill -0 "$app_pid" 2>/dev/null; then break; fi
    sleep 1
done
snapshot startup
if ! kill -0 "$app_pid" 2>/dev/null; then echo 'Application exited during startup'; exit 3; fi
for n in {1..24}; do
    for wait_index in {1..250}; do
        [[ -f /evidence/action-$n ]] && break
        if ! kill -0 "$app_pid" 2>/dev/null; then snapshot exit; exit 3; fi
        sleep 1
    done
    [[ -f /evidence/action-$n ]] || break
    read -r action label x y <"/evidence/action-$n"
    [[ "$label" =~ ^[a-z0-9-]+$ ]]
    case "$action" in
        click) [[ "$x" =~ ^[0-9]+$ && "$y" =~ ^[0-9]+$ && "$x" -lt 1280 && "$y" -lt 800 ]]
            xdotool mousemove "$x" "$y" click 1 ;;
        nexttab) xdotool mousemove "$x" "$y" click --repeat 14 1 ;;
        input) xdotool key ctrl+a; xdotool type 'Z:\evidence\copter.log' ;;
        enter) xdotool key Return ;;
        snap) : ;;
        done) break ;;
        *) exit 4 ;;
    esac
    echo "$(date -u +%FT%TZ) $action $label ${x:-} ${y:-}"
    sleep 2
    snapshot "$label"
done
