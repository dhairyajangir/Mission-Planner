set -euo pipefail
wait_window() {
    local pattern="$1" candidate
    for ((i=0;i<90;i++)); do
        candidate=$(xdotool search --onlyvisible --name "$pattern" 2>/dev/null | head -1 || true)
        if [[ -n "$candidate" ]]; then printf '%s' "$candidate"; return 0; fi
        kill -0 "$app_pid" || return 1
        sleep 1
    done
    return 1
}
grep -Fq 'appload time' /evidence/release.log
main=$(xdotool search --onlyvisible --maxdepth 1 --name '^Mission Planner' | head -1)
xdotool windowfocus "$main"
echo "$(date -u +%FT%TZ) open Ctrl+F tools"
xdotool key --clearmodifiers ctrl+f
tool=$(wait_window '^mag calb log$')
sleep 3
snapshot tools
xwininfo -id "$tool" > /evidence/tool.txt
echo "$(date -u +%FT%TZ) click named mag calb log"
xdotool mousemove --window "$tool" 40 6 click 1
wait_window '^Open$'
sleep 3
snapshot picker
echo "$(date -u +%FT%TZ) open archived one-heartbeat fixture"
xdotool type --clearmodifiers /evidence/control.tlog
xdotool key --clearmodifiers Return
for ((i=0;i<75;i++)); do
    if grep -Fq 'Extracted 0 data points' /evidence/release.log; then break; fi
    sleep 1
done
sleep 4
xdotool mousemove 1200 740
snapshot result
xwd -silent -root -out /evidence/result-root.xwd
sha256sum /evidence/control.tlog
