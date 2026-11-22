#!/bin/bash
set -euo pipefail
umask 077
mkdir -p /tmp/.X11-unix /tmp/framebuffer "$HOME/.config" "$HOME/.local/share"
chmod 1777 /tmp/.X11-unix
mono --version >mono-version.txt
cat /proc/net/dev >interfaces.txt
Xvfb :29 -fbdir /tmp/framebuffer -screen 0 1280x800x24 -nolisten tcp >xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for i in {1..40}; do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep 0.1
done
xdpyinfo >/dev/null
mono --interp /usr/lib/mono/4.5/mcs.exe -platform:x64 -out:probe.exe \
    -r:Interfaces.dll -r:MAVLink.dll -r:MissionPlanner.Comms.dll -r:MissionPlanner.ArduPilot.dll \
    -r:MissionPlanner.Utilities.dll -r:System.Windows.Forms.dll -r:System.Drawing.dll -r:System.Xml.Linq.dll \
    -r:Microsoft.CSharp.dll -r:/usr/lib/mono/4.7.2-api/Facades/netstandard.dll \
    MemorySerial.cs PagePaint.cs >compile.log 2>&1
timeout 85s mono --interp probe.exe >release.log 2>&1
