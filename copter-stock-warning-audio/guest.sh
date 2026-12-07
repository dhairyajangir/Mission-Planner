#!/usr/bin/env bash
set -euo pipefail
exec >/evidence/guest.log 2>&1
cat /proc/net/dev
[[ ! -e /dev/snd && ! -e /mnt/c && ! -e /mnt/e && ! -e /evidence/tts.wav ]]
echo 'No sound device or prior WAV'
cp /evidence/festivalrc "$HOME/.festivalrc"
command -v festival
festival --version
if [[ "$1" == reference ]]; then
    printf '%s\n' '(SayText "Offline audio check")' '(quit)' | festival
    test -s /evidence/tts.wav
    exit
fi
mkdir -p "$XDG_DATA_HOME/Mission Planner" "$HOME/.config" /tmp/.X11-unix
cp /evidence/config.xml /evidence/warnings.xml "$XDG_DATA_HOME/Mission Planner/"
chmod 1777 /tmp/.X11-unix
Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp >/evidence/xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for i in {1..50}; do xdpyinfo >/dev/null 2>&1 && break; sleep 0.2; done
mono /opt/mp/MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" 2>/dev/null || true' EXIT
for i in {1..110}; do
    grep -Fq 'appload time' /evidence/release.log && break
    kill -0 "$app_pid"
    sleep 1
done
grep -F 'appload time' /evidence/release.log
date -u +%FT%TZ
sleep 20
date -u +%FT%TZ
kill -0 "$app_pid"
xwininfo -root -tree | grep -m 1 'Mission Planner ' || true
printf 'WAV present at end: '
if [[ -s /evidence/tts.wav ]]; then echo yes; else echo no; fi
