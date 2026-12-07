wait_log() {
    for ((i=0;i<180;i++)); do
        grep -Fq "$1" /evidence/release.log && return 0
        kill -0 "$app_pid" 2>/dev/null || return 1
        sleep 1
    done
    return 1
}
retain_log() {
    mkdir -p /evidence/telemetry
    find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \;
}
click_at() {
    printf '%s click (%s,%s) %s\n' "$(date -u +%FT%TZ)" "$1" "$2" "$3"
    xdotool mousemove "$1" "$2" click 1
}
wait_log 'appload time'
for ((i=0;i<180;i++)); do
    main=$(xdotool search --onlyvisible --name 'Mission Planner.*ArduCopter' | head -1 || true)
    [[ -n "$main" ]] && break
    sleep 1
done
test -n "$main"
sleep 8
click_at 207 116 SETUP
wait_log 'TotalReceived 1431 TotalReported 1431'
sleep 5
click_at 159 193 'Mandatory Hardware'
sleep 5
snapshot mandatory
click_at 154 552 ADSB
wait_log 'ConfigADSB ADSB'
wait_log 'Activate Done'
sleep 8
snapshot adsb
{
    for control in 'Flight Identification:' 'ADSB Type (ADSB_TYPE)' 'Aircraft Registration'; do
        echo "$control"
        xdotool search --name "$control" | while read -r wid; do
            xwininfo -id "$wid"
        done || true
    done
} > /evidence/visibility.txt
xdotool getwindowgeometry "$main"
xdotool windowsize "$main" 1150 610
sleep 12
snapshot resized
retain_log
