wait_log() {
    for ((i=0;i<45;i++)); do
        grep -Fq "$1" /evidence/release.log && return 0
        kill -0 "$app_pid" || break
        sleep 1
    done
    snapshot blocked
    return 1
}
open_nav() {
    local target="$1" label="$2"
    local window
    window=$(xdotool search --onlyvisible --maxdepth 20 --name "^$target$" | head -1)
    [[ "$window" =~ ^[0-9]+$ ]]
    printf '%s click menu %s id %s\n' "$(date -u +%FT%TZ)" "$target" "$window"
    xdotool mousemove --window "$window" 48 13 click 1
    xdotool mousemove 1248 765
    sleep 2
    snapshot "$label-early"
    sleep 10
    snapshot "$label"
}
wait_log 'appload time'
echo "$(date -u +%FT%TZ) click SETUP"
xdotool mousemove 207 116 click 1
wait_log 'Open MissionPlanner.GCSViews.InitialSetup'
sleep 5
snapshot setup
open_nav 'Install Firmware' manifest
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigFirmwareManifest Install Firmware'
open_nav 'Install Firmware Legacy' legacy
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigFirmware Install Firmware Legacy'
sleep 8
snapshot legacy-settled
date -u
