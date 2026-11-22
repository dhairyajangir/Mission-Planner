#!/usr/bin/env bash
set -euo pipefail
exec >/evidence/observation.log 2>&1
date -u +%FT%TZ
cat /proc/net/dev
ls /dev
profile="$XDG_DATA_HOME/Mission Planner"
mkdir -p "$profile" "$XDG_CONFIG_HOME" /tmp/.X11-unix /tmp/fb /evidence/frames
chmod 1777 /tmp/.X11-unix
cp /evidence/config.xml /evidence/warnings.xml "$profile/"
sha256sum /evidence/archive.tlog "$profile/warnings.xml" /opt/mp/MissionPlanner.exe
Xvfb "$DISPLAY" -fbdir /tmp/fb -screen 0 1280x800x24 -nolisten tcp >/evidence/xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for i in {1..25}; do if xdpyinfo >/dev/null 2>&1; then break; fi; sleep 1; done
# Its argument parser recognizes a relative existing filename; leading / denotes an option.
mono MissionPlanner.exe ../../evidence/archive.tlog >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" 2>/dev/null || true' EXIT
for i in {1..200}; do
    grep -Fq 'Open logfile' /evidence/release.log && grep -Fq 'appload time' /evidence/release.log && break
    kill -0 "$app_pid" || exit 2
    sleep 1
done
sleep 4
cp /tmp/fb/Xvfb_screen0 /evidence/pre-play.xwd
main=$(xdotool search --onlyvisible --maxdepth 1 --name '^Mission Planner 1\.3\.83' | head -1)
[[ "$main" =~ ^[0-9]+$ ]]
grep -F 'Open logfile' /evidence/release.log
xdotool windowfocus "$main"
xdotool key space
date -u +%s.%N > /evidence/play-utc
echo 'Sent normal DATA playback shortcut Space'
for i in {0..51}; do
    printf '%d,%s\n' "$i" "$(date -u +%s.%N)" >> /evidence/times.csv
    cp /tmp/fb/Xvfb_screen0 "/evidence/frames/$i.xwd"
    sleep 2
done
xwininfo -root -tree >/evidence/windows.txt
