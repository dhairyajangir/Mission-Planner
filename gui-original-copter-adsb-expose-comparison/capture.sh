#!/usr/bin/env bash
set -euo pipefail
exec > /evidence/observation.log 2>&1
date -u
cat /proc/net/dev
ls -l /dev
mono --version
sha256sum MissionPlanner.exe MissionPlanner.Utilities.dll MissionPlanner.Comms.dll MissionPlanner.Controls.dll
mkdir -p "$HOME/.config" "$HOME/.local/share" /tmp/.X11-unix
chmod 1777 /tmp/.X11-unix
mkdir -p /tmp/framebuffer
Xvfb "$DISPLAY" -fbdir /tmp/framebuffer -screen 0 1280x800x24 -nolisten tcp > /evidence/xvfb.log 2>&1 &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for ((i=0;i<30;i++)); do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep 0.2
done
xdpyinfo >/evidence/display.txt
if [[ "${USE_COPTER:-0}" == 1 ]]; then
    sha256sum /sim/arducopter
    (cd /sim && exec ./arducopter --model +) > /evidence/copter.log 2>&1 &
    sitl_pid=$!
fi
if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then
    xdotool keydown Shift_L
    echo 'Holding Shift during startup (built-in skip-plugin path).'
elif [[ "${SKIP_STARTUP_PLUGINS:-0}" == 2 ]]; then
    profile="$XDG_DATA_HOME/Mission Planner"
    mkdir -p "$profile"
    plugins=$(find /opt/mp/plugins -maxdepth 1 -type f \( -iname '*.cs' -o -iname '*.dll' \) -printf '%f\n' | tr '[:upper:]' '[:lower:]' | sort | paste -sd ';')
    {
        printf '<?xml version="1.0" encoding="utf-8"?>\n<Config><DisabledPlugins>%s</DisabledPlugins>\n' "$plugins"
        if [[ "${USE_COPTER:-0}" == 1 ]]; then
            printf '<AutoConnect>[]</AutoConnect><comport>TCP</comport>\n'
            printf '<fw_check>%s</fw_check><update_check>%s</update_check><beta_updates>false</beta_updates>\n' "$(date +%m/%d/%Y)" "$(date +%m/%d/%Y)"
        fi
        printf '</Config>\n'
    } >"$profile/config.xml"
    cp "$profile/config.xml" /evidence/initial-user-config.xml
    echo 'Saved the exact test user profile as initial-user-config.xml.'
fi
mono --interp --debug --trace=M:MissionPlanner.Controls.BackstageView.BackstageView:ActivatePage,M:MissionPlanner.Controls.BackstageView.BackstageViewButton:set_IsSelected,M:MissionPlanner.Controls.BackstageView.BackstageViewButton:OnPaint,M:MissionPlanner.GCSViews.ConfigurationView.ConfigMandatory:Activate,M:MissionPlanner.GCSViews.ConfigurationView.ConfigADSB:Activate,M:MissionPlanner.GCSViews.ConfigurationView.ConfigADSB:BindParamList,M:MissionPlanner.Controls.BackstageView.BackstageView:lnkButton_DoubleClick MissionPlanner.exe >/evidence/release.log 2>&1 &
app_pid=$!
trap 'kill "$app_pid" "$display_pid" ${sitl_pid:+"$sitl_pid"} ${observer_pid:+"$observer_pid"} 2>/dev/null || true' EXIT
snapshot() {
    for attempt in {1..6}; do xwininfo -root -tree > "/evidence/windows-$1.txt" && break; sleep 1; done
    cp /tmp/framebuffer/Xvfb_screen0 "/evidence/screen-$1.xwd"
}
stamp() { date -u +%FT%T.%NZ; }
finish() {
    printf '%s %s\n' "$(stamp)" "$1" | tee /evidence/outcome.txt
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
require_marker window '^[[:space:]]+ADSB$' 35 no-adsb-control
click_control '^[[:space:]]+ADSB$' adsb
require_marker log 'ConfigADSB ADSB' 60 no-adsb
xdotool mousemove 1230 750
require_marker log 'LEAVE: MissionPlanner.GCSViews.ConfigurationView.ConfigADSB:Activate' 70 no-activation-return
echo "$(stamp) completed activation before matched observations"
observe_pane() {
    local phase="$1" title xid
    if xdotool search --onlyvisible --name '^Foreground expose control$' >/dev/null 2>&1; then
        finish "foreground control still mapped at $phase"
        exit 0
    fi
    echo "$(stamp) begin uncovered $phase"
    snapshot "$phase"
    xwd -silent -root -out "/evidence/root-$phase.xwd"
    for symbol in id registration; do
        case "$symbol" in id) title='^Flight Identification:$';; registration) title='^Aircraft Registration$';; esac
        xid=$(xdotool search --onlyvisible --name "$title" | head -1 || true)
        if [[ -n "$xid" ]]; then
            xwininfo -id "$xid" > "/evidence/geometry-$symbol-$phase.txt"
            timeout 3 xwd -silent -id "$xid" -out "/evidence/client-$symbol-$phase.xwd" || echo "client image unavailable $symbol $phase"
        fi
    done
    echo "$(stamp) end uncovered $phase"
}
sleep 2
observe_pane untouched-start
sleep 12
observe_pane before
xmessage -title 'Foreground expose control' -geometry 1278x798+0+0 -background '#52b99a' 'Local display control' >/evidence/cover.log 2>&1 &
cover_pid=$!
require_marker window '^Foreground expose control$' 15 no-cover
cover=$(xdotool search --onlyvisible --name '^Foreground expose control$' | head -1)
xdotool windowraise "$cover"
sleep 2
echo "$(stamp) cover visible $cover"
xwininfo -root -tree >/evidence/windows-covered.txt
xwininfo -id "$cover" >/evidence/geometry-cover.txt
# Record selected raw root pixel words from the continuously mapped Xvfb framebuffer.
# Keep the covered display out of the application screenshot sequence.
python3 - <<'PY'
import struct
from pathlib import Path
raw=Path('/tmp/framebuffer/Xvfb_screen0').read_bytes()
h=struct.unpack('>25I',raw[:100])
size,version,fmt,depth,w,height,xoff,order,unit,bitorder,pad,bpp,stride,vis,r,g,b,bpr,entries,ncolors,*rest=h
assert version==7 and fmt==2 and bpp==32 and (w,height)==(1280,800)
base=size+ncolors*12
out=['x\ty\trgb']
for x,y in [(100,110),(350,180),(700,260),(1140,620),(1230,720)]:
    k=base+y*stride+x*4
    word=int.from_bytes(raw[k:k+4],'little' if order==0 else 'big')
    def channel(mask): return (word & mask)//(mask & -mask)
    out.append('%d\t%d\t%02x%02x%02x'%(x,y,channel(r),channel(g),channel(b)))
Path('/evidence/covered-pixels.tsv').write_text('\n'.join(out)+'\n')
PY
sleep 2
echo "$(stamp) dismissing only local cover process $cover_pid"
kill "$cover_pid"
wait "$cover_pid" || true
for n in {1..30}; do
    if ! xdotool search --onlyvisible --name '^Foreground expose control$' >/dev/null 2>&1; then break; fi
    sleep 0.1
done
observe_pane after
sleep 12
observe_pane after-12
sleep 30
observe_pane after-42
finish 'matched expose observation complete'
