stamp() { date -u +%FT%T.%NZ; }
finish() {
    printf '%s %s\n' "$(stamp)" "$1" | tee /evidence/outcome.txt
    touch /evidence/stop-reader
    for n in {1..25}; do kill -0 "$reader_pid" 2>/dev/null || break; sleep 0.1; done
    mkdir -p /evidence/telemetry
    find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \;
}
waiting() {
    local title="$1" pattern="$2" limit="$3"
    for ((n=0;n<limit;n++)); do
        if [[ "$title" == log ]]; then
            grep -Fq "$pattern" /evidence/release.log && return 0
        else
            xdotool search --onlyvisible --name "$pattern" >/dev/null 2>&1 && return 0
        fi
        kill -0 "$app_pid" 2>/dev/null || break
        sleep 1
    done
    return 1
}
require_marker() {
    if ! waiting "$1" "$2" "$3"; then
        snapshot "$4"
        finish "stopped at $4"
        exit 0
    fi
    echo "$(stamp) observed $2"
}
get_sample() {
    stamp > "/evidence/request-$1"
    echo "$(stamp) requested $1"
    for ((n=0;n<60;n++)); do
        [[ -f "/evidence/done-$1" ]] && return 0
        sleep 0.15
    done
    snapshot "$1-sample-wait"
    finish "no completed stack at $1"
    exit 0
}
sleep 10
snapshot startup
require_marker log 'appload time' 115 startup-deadline
snapshot loaded
require_marker window '^TCP$' 20 no-tcp-selection
xdotool mousemove 1140 122 click 1
require_marker window '^remote host$' 20 no-host-prompt
snapshot host-prompt
xdotool key ctrl+a
xdotool type '127.0.0.1'
xdotool key Return
require_marker window '^remote Port$' 20 no-port-prompt
snapshot port-prompt
xdotool key ctrl+a
xdotool type '5760'
xdotool key Return
require_marker window 'ArduCopter V4.8.0-dev' 60 no-vehicle-title
require_marker log 'Done 0 15968' 60 no-packed-list
snapshot connected
xdotool mousemove 207 116 click 1
require_marker log 'Open MissionPlanner.GCSViews.InitialSetup' 45 no-setup
require_marker log 'TotalReceived 1431 TotalReported 1431' 40 incomplete-setup
require_marker window '^>> Mandatory Hardware$' 35 no-mandatory-control
sleep 6
snapshot setup-menu
click_control() {
    local regex="$1" stage="$2" geom
    local id
    id=$(xdotool search --onlyvisible --name "$regex" | head -1)
    geom=$(xwininfo -id "$id")
    printf '%s %s target %s\n%s\n' "$(stamp)" "$stage" "$id" "$geom"
    xdotool mousemove --window "$id" 68 15
    sleep 0.4
    xdotool click 1
}
click_control '^>> Mandatory Hardware$' mandatory
require_marker log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigMandatory' 45 no-mandatory
sleep 7
xdotool mousemove 1230 750
snapshot mandatory
get_sample mandatory
click_second=$SECONDS
echo "$(stamp) click ADSB"
require_marker window '^[[:space:]]+ADSB$' 35 no-adsb-control
click_control '^[[:space:]]+ADSB$' adsb
require_marker log 'ConfigADSB ADSB' 60 no-adsb
xdotool mousemove 1230 750
for delay in 15 45 90; do
    while ((SECONDS < click_second + delay)); do sleep 0.25; done
    echo "$(stamp) elapsed=$((SECONDS-click_second)) adsb-$delay"
    snapshot "adsb-$delay"
    get_sample "adsb-$delay"
done
finish 'display and samples finished'
