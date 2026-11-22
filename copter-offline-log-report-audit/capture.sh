#!/bin/bash
set -euo pipefail
mkdir -p /tmp/.X11-unix /tmp/fb "$HOME/.config" "$HOME/.local/share"
chmod 1777 /tmp/.X11-unix
cat /proc/net/dev >interfaces.txt
mono --version >mono-version.txt
Xvfb :29 -fbdir /tmp/fb -screen 0 1024x768x24 -nolisten tcp >xvfb.log 2>&1 &
xp=$!
trap 'kill "$xp" 2>/dev/null || true' EXIT
for i in {1..40}; do xdpyinfo >/dev/null 2>&1 && break; sleep 0.2; done
xdpyinfo >/dev/null
mono --interp /usr/lib/mono/4.5/mcs.exe -r:System.Drawing.dll -r:System.Windows.Forms.dll -out:report.exe ReportWindow.cs
mono --interp report.exe >component.log 2>&1 &
rp=$!
trap 'kill "$rp" "$xp" 2>/dev/null || true' EXIT
for i in {1..100}; do
    [[ -f runtime.txt ]] && break
    kill -0 "$rp" || { cat component.log; exit 1; }
    sleep 0.3
done
[[ -f runtime.txt ]]
wid=$(xdotool search --onlyvisible --name '^LogAnalyzer$' | head -1)
[[ -n "$wid" ]]
xdotool windowfocus "$wid"
xdotool mousemove 900 720
for stage in top bottom selected; do
    if [[ "$stage" == top ]]; then xdotool key ctrl+Home; elif [[ "$stage" == bottom ]]; then xdotool key ctrl+End; else xdotool key ctrl+a; fi
    sleep 1
    touch "$stage.signal"
    for i in {1..35}; do [[ -f "$stage-position.txt" ]] && break; sleep 0.2; done
    [[ -f "$stage-position.txt" ]]
    xwininfo -id "$wid" >"$stage-geometry.txt"
    cp /tmp/fb/Xvfb_screen0 "$stage.xwd"
done
touch done.signal
wait "$rp"
# Separate fresh process renders the same stock form without calling the application theme.
rm -f done.signal
mono --interp report.exe plain >plain-component.log 2>&1 &
rp=$!
for i in {1..100}; do
    wid=$(xdotool search --onlyvisible --name '^LogAnalyzer$' | head -1 || true)
    [[ -n "$wid" ]] && break
    sleep 0.2
done
[[ -n "$wid" ]]
xdotool windowfocus "$wid"
xdotool key ctrl+Home
sleep 1
touch plain.signal
for i in {1..35}; do [[ -f plain-position.txt ]] && break; sleep 0.2; done
[[ -f plain-position.txt ]]
xwininfo -id "$wid" >plain-geometry.txt
cp /tmp/fb/Xvfb_screen0 plain.xwd
touch done.signal
wait "$rp"
