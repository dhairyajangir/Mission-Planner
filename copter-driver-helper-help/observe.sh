#!/usr/bin/env bash
set -euo pipefail
cd /opt/mp
mkdir -p /evidence/fb
Xvfb "$DISPLAY" -screen 0 1280x900x24 -nolisten tcp -fbdir /evidence/fb >/evidence/xvfb.log 2>&1 &
for i in $(seq 1 20); do xdpyinfo >/dev/null 2>&1 && break; sleep 1; done
export WINEDEBUG=-all
if [[ ! -f /prefix/system.reg ]]; then
    timeout 350 /usr/lib/wine/wine64 wineboot.exe --init >/evidence/boot.log 2>&1
fi
cat /proc/net/dev > /evidence/interfaces.txt
ls -1 /dev > /evidence/devices.txt
ls -1a /opt/mp > /evidence/payloads.txt
snapshot() {
    local phase=$1
    (cd /prefix/drive_c/windows && find inf system32/drivers -type f -exec sha256sum {} + | sort) >"/evidence/drivers-$phase.txt"
}
snapshot before
WINEDEBUG=+process,+setupapi /usr/lib/wine/wine64 /opt/mp/DPInstx64.exe '/?' >/evidence/helper.log 2>&1 &
app=$!
for i in $(seq 1 55); do
    xwininfo -root -tree > /evidence/window-tree.txt
    id=$(sed -n -E 's/^[[:space:]]*(0x[[:xdigit:]]+) "[^"]+"[^\n]*[Dd][Pp][Ii][Nn][Ss][Tt][^\n]*/\1/p' /evidence/window-tree.txt | head -1)
    if [[ -n "$id" ]]; then
        sleep 3
        xprop -id "$id" > /evidence/window-properties.txt
        owner=$(sed -n -E 's/^_NET_WM_PID\(CARDINAL\) = ([0-9]+).*/\1/p' /evidence/window-properties.txt)
        if [[ -n "$owner" && -r "/proc/$owner/cmdline" ]]; then
            tr '\0' '\n' < "/proc/$owner/cmdline" > /evidence/window-owner.txt
            readlink "/proc/$owner/exe" >> /evidence/window-owner.txt
        fi
        cp /evidence/fb/Xvfb_screen0 /evidence/help.xwd
        snapshot visible
        echo "Window $id, owner PID $owner; helper PID $app" > /evidence/result.txt
        break
    fi
    kill -0 "$app" 2>/dev/null || break
    sleep 1
done
if [[ ! -f /evidence/help.xwd ]]; then
    cp /evidence/fb/Xvfb_screen0 /evidence/last.xwd
    echo "No helper window identified" > /evidence/result.txt
    if ! kill -0 "$app" 2>/dev/null; then
        status=0
        wait "$app" || status=$?
        echo "Wine launcher exited with status $status" >> /evidence/result.txt
    else
        echo "Wine launcher still running when observation ended" >> /evidence/result.txt
    fi
    snapshot final
fi
