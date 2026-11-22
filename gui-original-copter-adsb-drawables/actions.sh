wait_log() {
    for ((i=0;i<160;i++)); do
        grep -Fq "$1" /evidence/release.log && return 0
        kill -0 "$app_pid" || return 1
        sleep 1
    done
    return 1
}
retain_log() {
    mkdir -p /evidence/telemetry
    find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \;
}
one() {
    xdotool search --onlyvisible --name "$1" | head -1
}
client() {
    local label="$1" xid="$2"
    if [[ -n "$xid" ]]; then
        xwininfo -id "$xid" > "/evidence/geometry-$label.txt"
        xwd -silent -id "$xid" -out "/evidence/client-$label.xwd" || echo "xwd failed for $label"
    fi
}
capture_adsb() {
    local label="$1"
    snapshot "$label"
    xwd -silent -root -out "/evidence/root-$label.xwd" || echo "root xwd unavailable"
    client "flightid-$label" "$(one '^Flight Identification:$' || true)"
    client "registration-$label" "$(one '^Aircraft Registration$' || true)"
    client "type-$label" "$(one '^ADSB Type' || true)"
}
wait_log 'appload time'
for ((i=0;i<180;i++)); do
    main=$(one 'Mission Planner.*ArduCopter' || true)
    [[ -n "$main" ]] && break
    sleep 1
done
test -n "$main"
sleep 8
xdotool mousemove 207 116 click 1
wait_log 'TotalReceived 1431 TotalReported 1431'
sleep 5
xdotool mousemove 159 193 click 1
sleep 5
xdotool mousemove 1230 750
snapshot mandatory
client mandatory-menu "$(one '>> Mandatory Hardware' || true)"
xwd -silent -root -out /evidence/root-mandatory.xwd || echo 'reference root xwd unavailable'
echo "$(date -u +%FT%TZ) normal double click ADSB navigation row"
xdotool mousemove 154 552 click --repeat 2 --delay 90 1
wait_log 'ConfigADSB ADSB'
wait_log 'Activate Done'
sleep 8
xdotool mousemove 1230 750
capture_adsb before
top=$(xdotool search --onlyvisible --maxdepth 1 --name '^ADSB$' | head -1 || true)
echo "top-level ADSB before exposure: ${top:-absent}"
client top-before "$top"
# Cover and uncover the projected row locations using an independent regular X window.
xmessage -name 'ExposureReference' -title 'ExposureReference' -geometry 930x500+256+150 -bg white -fg black 'Framebuffer exposure reference' >/dev/null 2>&1 &
cover_pid=$!
for ((i=0;i<15;i++)); do
    cover=$(xdotool search --onlyvisible --maxdepth 1 --name '^ExposureReference$' | head -1 || true)
    [[ -n "$cover" ]] && break
    sleep 1
done
test -n "$cover"
xdotool windowraise "$cover"
sleep 2
snapshot covered
xdotool windowmove "$cover" 1240 750
kill "$cover_pid"
wait "$cover_pid" || true
sleep 8
capture_adsb exposed
top=$(xdotool search --onlyvisible --maxdepth 1 --name '^ADSB$' | head -1 || true)
client top-exposed "$top"
# If the first double click expanded the menu or was delayed by first activation, retry
# on the already registered, selected navigation row. No controls inside the pane are clicked.
if [[ -z "$top" ]]; then
    echo "$(date -u +%FT%TZ) second double click ADSB navigation row"
    xdotool mousemove 154 552 click --repeat 2 --delay 90 1
    sleep 8
    xdotool mousemove 1230 750
    capture_adsb retry
    top=$(xdotool search --onlyvisible --maxdepth 1 --name '^ADSB$' | head -1 || true)
    client top-retry "$top"
fi
echo "final top-level ADSB: ${top:-absent}"
retain_log
