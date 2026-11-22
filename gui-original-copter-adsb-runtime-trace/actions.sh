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
echo "$(date -u +%FT%TZ) click ADSB"
xdotool mousemove 154 552 click 1
wait_log 'ConfigADSB ADSB'
wait_log 'Activate Done'
sleep 10
xdotool mousemove 1230 750
snapshot adsb
echo "$(date -u +%FT%TZ) click Mandatory after ADSB"
xdotool mousemove 159 193 click 1
sleep 7
xdotool mousemove 1230 750
snapshot after
echo "$(date -u +%FT%TZ) request Mono thread dump"
kill -QUIT "$app_pid"
sleep 4
retain_log
