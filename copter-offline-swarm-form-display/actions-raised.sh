wait_window() {
    local name="$1" candidate
    for ((i=0;i<60;i++)); do
        candidate=$(xdotool search --onlyvisible --name "$name" 2>/dev/null | head -1 || true)
        if [[ -n "$candidate" ]]; then printf '%s' "$candidate"; return 0; fi
        kill -0 "$app_pid" || return 1
        sleep 0.5
    done
    return 1
}
sockets() {
    for file in tcp tcp6 udp udp6; do
        printf '\n%s\n' "$file"
        cat "/proc/net/$file"
    done > "/evidence/sockets-$1.txt"
}
grep -Fq 'appload time' /evidence/release.log
main=$(xdotool search --onlyvisible --maxdepth 1 --name '^Mission Planner' | head -1)
xdotool windowfocus "$main"
echo "$(date -u +%FT%TZ) open local tools"
xdotool key --clearmodifiers ctrl+f
button=$(wait_window '^Swarm$')
tools=$(wait_window '^temp$')
xdotool windowraise "$tools"
xdotool windowfocus "$tools"
sleep 6
xdotool mousemove --window "$button" 40 6
xdotool getmouselocation --shell > /evidence/pointer-entry.txt
echo "expected tools window $tools" >> /evidence/pointer-entry.txt
snapshot tools
sockets tools
xwininfo -id "$button" >/evidence/entry.txt
echo "$(date -u +%FT%TZ) click empty form menu entry"
xdotool mousemove --window "$button" 40 6 click 1
if ! form=$(wait_window '^Control$'); then snapshot after-entry; exit 1; fi
xdotool windowraise "$form"
xdotool windowfocus "$form"
xdotool mousemove 1200 740
sleep 3
xwininfo -id "$form" >/evidence/form.txt
xwininfo -id "$form" -tree >/evidence/form-tree.txt
snapshot form
xwd -silent -root -out /evidence/root-form.xwd
sockets form
echo "$(date -u +%FT%TZ) close standalone form"
xdotool windowfocus "$form"
xdotool key --clearmodifiers alt+F4
sleep 2
if xdotool search --onlyvisible --name '^Control$' >/dev/null 2>&1; then
    echo 'Send standard WM_DELETE_WINDOW to the named standalone form.'
    xprop -id "$form" WM_PROTOCOLS > /evidence/form-protocols.txt
    grep -q 'WM_DELETE_WINDOW' /evidence/form-protocols.txt
    mcs -out:/tmp/CloseWindow.exe /evidence/CloseWindow.cs
    mono /tmp/CloseWindow.exe "$form"
fi
for ((i=0;i<20;i++)); do
    if ! xdotool search --onlyvisible --name '^Control$' >/dev/null 2>&1; then break; fi
    sleep 0.4
done
if xdotool search --onlyvisible --name '^Control$' >/dev/null 2>&1; then snapshot close-pending; exit 1; fi
xdotool windowraise "$tools"
xdotool windowfocus "$tools"
sleep 2
snapshot back
sockets back
test "$(wait_window '^Swarm$')" == "$button"
kill -0 "$app_pid"
find "$HOME" -name '*.tlog' -type f > /evidence/telemetry-files.txt
echo "$(date -u +%FT%TZ) returned to original tools menu"
