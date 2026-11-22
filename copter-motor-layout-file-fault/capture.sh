#!/bin/bash
set -euo pipefail
mkdir -p /tmp/.X11-unix /tmp/fb "$HOME/.config" "$HOME/.local/share"
chmod 1777 /tmp/.X11-unix
cat /proc/net/dev > /evidence/interfaces.txt
mono --version > /evidence/mono-version.txt
Xvfb :29 -fbdir /tmp/fb -screen 0 1024x768x24 -nolisten tcp >/evidence/xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for i in {1..40}; do xdpyinfo >/dev/null 2>&1 && break; sleep 0.2; done
mono --interp /usr/lib/mono/4.5/mcs.exe -r:System.Windows.Forms.dll -r:System.Drawing.dll -out:display.exe /evidence/Display.cs
cp MissionPlanner.exe.config display.exe.config
for phase in baseline missing restored; do
    if [[ $phase == missing ]]; then mv /opt/mp/APMotorLayout.json /tmp/original-layout.json; fi
    if [[ $phase == restored ]]; then mv /tmp/original-layout.json /opt/mp/APMotorLayout.json; fi
    if [[ -f APMotorLayout.json ]]; then sha256sum APMotorLayout.json > "/evidence/$phase-file.txt"; else echo ABSENT > "/evidence/$phase-file.txt"; fi
    mono --interp display.exe "$phase" > "/evidence/$phase-process.log" 2>&1 &
    pid=$!
    for i in {1..65}; do
        [[ -f "/evidence/$phase.txt" ]] && break
        kill -0 "$pid" || { cat "/evidence/$phase-process.log"; exit 1; }
        sleep 0.4
    done
    test -f "/evidence/$phase.txt"
    cp /tmp/fb/Xvfb_screen0 "/evidence/$phase.xwd"
    xwininfo -root -tree > "/evidence/$phase-tree.txt"
    touch "/evidence/$phase.captured"
    wait "$pid"
done
