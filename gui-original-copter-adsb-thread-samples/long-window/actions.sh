sample_main() {
    local stage="$1" task="/proc/$app_pid/task/$app_pid" sample rest busy queued slices
    local fields uptime idle chan
    echo -e 'sample\tuptime_s\tstate\tutime_ticks\tstime_ticks\tstart_ticks\twchan\truntime_ns\trunqueue_ns\tslices' > "/evidence/samples-$stage.tsv"
    for ((sample=0; sample<32; sample++)); do
        read -r uptime idle < /proc/uptime
        rest=$(cat "$task/stat")
        read -ra fields <<< "${rest##*) }"
        read -r busy queued slices < "$task/schedstat"
        chan=$(cat "$task/wchan")
        printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$sample" "$uptime" "${fields[0]}" "${fields[11]}" "${fields[12]}" "${fields[19]}" "$chan" "$busy" "$queued" "$slices" >> "/evidence/samples-$stage.tsv"
        sleep 0.15
    done
}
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
{ 
    echo "app_pid=$app_pid"
    echo "clk_tck=$(getconf CLK_TCK)"
    grep -E '^(Name|Pid|Tgid|Threads|voluntary_ctxt_switches|nonvoluntary_ctxt_switches):' "/proc/$app_pid/task/$app_pid/status"
    tr '\0' ' ' < "/proc/$app_pid/cmdline"
    echo
} > /evidence/thread-identity.txt
echo "$(date -u +%FT%TZ) begin Mandatory samples"
sample_main mandatory
echo "$(date -u +%FT%TZ) end Mandatory samples"
echo "$(date -u +%FT%TZ) click ADSB"
click_second=$SECONDS
xdotool mousemove 154 552 click 1
sample_main transition
wait_log 'ConfigADSB ADSB'
xdotool mousemove 1230 750
for delay in 15 45 90; do
    while (( SECONDS < click_second + delay )); do sleep 1; done
    echo "$(date -u +%FT%TZ) capture ADSB $delay seconds; elapsed=$((SECONDS-click_second))"
    snapshot "adsb-$delay"
    xwd -silent -root -out "/evidence/root-adsb-$delay.xwd"
    sample_main "adsb-$delay"
done
retain_log
