wait_log() {
    for ((n=0;n<150;n++)); do
        grep -Fq "$1" /evidence/release.log && return 0
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
find_named() {
    for ((n=0;n<200;n++)); do
        found=$(xdotool search --onlyvisible --maxdepth 25 --name "$1" | head -1) || :
        [[ "$found" =~ ^[0-9]+$ ]] && return 0
        sleep 1
    done
    snapshot missing-menu
    return 1
}
paired() {
    snapshot "$1"
    xwd -silent -root -out "/evidence/root-$1.xwd"
}
retain_log() {
    mkdir -p /evidence/telemetry
    find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \;
    cp /evidence/release.log /evidence/before-termination.log
}
wait_log 'appload time'
find_named '^TCP5760-1-QUADROTOR$'
wait_log 'MAVFtp - Done '
main=
for candidate in $(xdotool search --onlyvisible --maxdepth 1 --name '^Mission Planner 1'); do
    if xwininfo -id "$candidate" | grep -Eq 'Width: 1[0-9]{3}'; then main="$candidate"; break; fi
done
test -n "$main"
for ((n=0;n<120;n++)); do
    if ! xdotool search --onlyvisible --name '^Getting Params' >/dev/null; then break; fi
    sleep 1
done
if xdotool search --onlyvisible --name '^Getting Params' >/dev/null; then snapshot connection-modal; exit 1; fi
xdotool windowfocus "$main"
sleep 8
snapshot connected
echo "$(date -u +%FT%TZ) click SETUP"
xdotool mousemove 207 116 click 1
wait_log 'Open MissionPlanner.GCSViews.InitialSetup'
wait_log 'TotalReceived 1431 TotalReported 1431'
find_named '^>> Advanced$'
echo "$(date -u +%FT%TZ) click Advanced menu $found"
xdotool mousemove --window "$found" 42 12 click 1
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced Advanced'
sleep 8
xdotool mousemove 1248 765
paired advanced
find_named '^[[:space:]]*Script REPL$'
echo "$(date -u +%FT%TZ) click Script REPL menu $found"
xdotool mousemove --window "$found" 44 12 click 1
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigREPL Script REPL'
xdotool mousemove 1248 765
sleep 12
paired repl
sleep 48
paired settled
echo "$(date -u +%FT%TZ) capture with REPL selected before termination"
retain_log
