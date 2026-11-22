grep -Fq 'appload time' /evidence/release.log
record_state() {
    find "$HOME" -type f -ipath '*/sitl/*' -printf '%P\n' | sort >"/evidence/$1-cache.txt"
    for process in /proc/[0-9]*/comm; do
        cat "$process" 2>/dev/null || true
    done >"/evidence/$1-processes.txt"
}
xdotool mousemove 329 116 click 1
for n in {1..60}; do
    if xdotool search --onlyvisible --name '^Skip Download$' >/dev/null; then break; fi
    sleep 1
done
xdotool search --onlyvisible --name '^Skip Download$' >/dev/null
xdotool search --onlyvisible --name '^Multirotor$' >/dev/null
record_state before
test ! -s /evidence/before-cache.txt
snapshot before
date -u +%FT%T.%NZ
echo 'Selecting Multirotor in the empty private cache.'
xdotool mousemove 670 580 click 1
for n in {1..75}; do
    if xdotool search --onlyvisible --name 'Failed to download the SITL image' >/dev/null; then break; fi
    if xdotool search --onlyvisible --name '^ERROR$' >/dev/null; then break; fi
    sleep 1
done
snapshot result
record_state result
date -u +%FT%T.%NZ
if xdotool search --onlyvisible --name '^OK$' >/dev/null; then
    ok=$(xdotool search --onlyvisible --name '^OK$' | tail -1)
    xdotool mousemove --window "$ok" 14 8 click 1
    sleep 2
    snapshot dismissed
fi
