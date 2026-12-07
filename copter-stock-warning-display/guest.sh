#!/usr/bin/env bash
set -euo pipefail
exec >/evidence/observation.log 2>&1
date -u +%FT%TZ
cat /proc/net/dev
ls /dev
mono --version | head -1
profile="$XDG_DATA_HOME/Mission Planner"
mkdir -p "$profile" "$XDG_CONFIG_HOME" /tmp/.X11-unix /tmp/fb
chmod 1777 /tmp/.X11-unix
cp /evidence/config.xml /evidence/warnings.xml "$profile/"
sha256sum "$profile/warnings.xml" /opt/mp/MissionPlanner.exe
Xvfb "$DISPLAY" -fbdir /tmp/fb -screen 0 1280x800x24 -nolisten tcp >/evidence/xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for i in {1..25}; do if xdpyinfo >/dev/null 2>&1; then break; fi; sleep 1; done
mono MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" 2>/dev/null || true' EXIT
for i in {1..180}; do
    if grep -Fq 'appload time' /evidence/release.log; then break; fi
    kill -0 "$app_pid" || break
    sleep 1
done
sleep 7
xwininfo -root -tree >/evidence/windows.txt
cp /tmp/fb/Xvfb_screen0 /evidence/data.xwd
date -u +%FT%TZ
sleep 3
cp /tmp/fb/Xvfb_screen0 /evidence/data-later.xwd
date -u +%FT%TZ
grep -Fq 'appload time' /evidence/release.log
