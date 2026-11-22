wait_log() {
    for ((i=0;i<120;i++)); do
        grep -Fq "$1" /evidence/release.log && return 0
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
find_named() {
    local depth="$1" pattern="$2"
    for ((i=0;i<40;i++)); do
        found=$(xdotool search --onlyvisible --maxdepth "$depth" --name "$pattern" | head -1) || :
        [[ "$found" =~ ^[0-9]+$ ]] && return 0
        sleep 1
    done
    snapshot missing-control
    return 1
}
wait_log 'appload time'
echo "$(date -u +%FT%TZ) click SETUP"
xdotool mousemove 207 116 click 1
wait_log 'Open MissionPlanner.GCSViews.InitialSetup'
sleep 8
snapshot setup
find_named 20 '^>> Advanced$'
echo "$(date -u +%FT%TZ) click Advanced $found"
xdotool mousemove --window "$found" 42 12 click 1
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced Advanced'
sleep 7
xdotool mousemove 1248 765
snapshot advanced
find_named 20 '^Warning Manager$'
echo "$(date -u +%FT%TZ) click Warning Manager $found"
xdotool mousemove --window "$found" 35 10 click 1
find_named 1 '^Warning Manager$'
window="$found"
observe_window() {
    local label="$1"
    snapshot "$label"
    xwininfo -id "$window" > "/evidence/manager-$label.txt"
    cp /tmp/fb/Xvfb_screen0 "/evidence/framebuffer-$label.xwd"
    xwd -silent -id "$window" -out "/evidence/client-$label.xwd"
}
xdotool mousemove 1248 765
sleep 9
observe_window opened
xdotool windowraise "$window" windowfocus "$window" windowmove "$window" 140 120 windowsize "$window" 930 300
echo "$(date -u +%FT%TZ) raised focused moved resized $window"
sleep 14
observe_window settled
date -u
