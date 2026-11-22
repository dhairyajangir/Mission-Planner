# Copy the disposable Xvfb framebuffer directly while the setup tree changes.
snapshot() {
    local name="$1"
    xwininfo -root -tree > "/evidence/windows-$name.txt"
    cp /tmp/fb/Xvfb_screen0 "/evidence/screen-$name.xwd"
}
wait_page() {
    local wanted="$1"
    for ((try=0;try<45;try++)); do
        grep -Fq "$wanted" /evidence/release.log && return 0
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
click_navigation() {
    local pattern="$1" label="$2" window
    window=$(xdotool search --onlyvisible --maxdepth 20 --name "$pattern" | head -1)
    [[ "$window" =~ ^[0-9]+$ ]]
    echo "$(date -u +%FT%TZ) click sidebar $label"
    xdotool mousemove --window "$window" 51 13 click 1
    xdotool mousemove 1248 765
}
wait_page 'appload time'
echo "$(date -u +%FT%TZ) click SETUP"
xdotool mousemove 207 116 click 1
wait_page 'Open MissionPlanner.GCSViews.InitialSetup'
sleep 4
snapshot setup
click_navigation '^Secure$' Secure
wait_page 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigSecureAP Secure'
sleep 4
snapshot secure
sleep 6
snapshot secure-settled
date -u
