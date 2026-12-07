#!/usr/bin/env bash
set -euo pipefail
exec > /evidence/observation.log 2>&1
date -u
mono --version
cat /proc/net/dev
cd /opt/mp
sha256sum Updater.exe Updater.exe.config > /evidence/before.sha256
ls -1A > /evidence/before.files
ikdasm /opt/mp/Updater.exe > /evidence/stock.il
mkdir -p "$HOME" /tmp/fb /tmp/.X11-unix
chmod 1777 /tmp/.X11-unix
Xvfb "$DISPLAY" -fbdir /tmp/fb -screen 0 700x300x24 -nolisten tcp > /evidence/xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for ((i=0;i<80;i++)); do
    xdpyinfo >/dev/null 2>&1 && break
    sleep .1
done
xdpyinfo >/dev/null
xmessage -title 'Updater audit display control' 'Reference X window only' >/dev/null 2>&1 &
control_pid=$!
for ((i=0;i<60;i++)); do
    xdotool search --onlyvisible --name '^Updater audit display control$' > /dev/null && break
    sleep .1
done
xwininfo -root -tree > /evidence/control-tree.txt
grep -q '"Updater audit display control"' /evidence/control-tree.txt
cp /tmp/fb/Xvfb_screen0 /evidence/control.xwd
kill "$control_pid"
wait "$control_pid" || true
xwininfo -root -tree > /evidence/before-tree.txt
date -u +%FT%T.%NZ > /evidence/start.txt
mono /opt/mp/Updater.exe > /evidence/stdout.txt 2> /evidence/stderr.txt &
updater_pid=$!
sample=0
while kill -0 "$updater_pid" 2>/dev/null; do
    printf '\nSAMPLE %d %s\n' "$sample" "$(date -u +%FT%T.%NZ)" >> /evidence/sampled-trees.txt
    xwininfo -root -tree >> /evidence/sampled-trees.txt
    if [[ "$sample" == 1 ]]; then
        cp /tmp/fb/Xvfb_screen0 /evidence/updater-active.xwd
    fi
    ((sample+=1))
    if ((sample>=100)); then exit 3; fi
    sleep .15
done
wait "$updater_pid"
echo "$?" > /evidence/updater-exit.txt
date -u +%FT%T.%NZ > /evidence/end.txt
sleep 1
xwininfo -root -tree > /evidence/after-tree.txt
sha256sum Updater.exe Updater.exe.config > /evidence/after.sha256
ls -1A > /evidence/after.files
