#!/bin/bash
set -euo pipefail

capture_stage() {
    local stage=$1
    printf '%s %s\n' "$(date -u +%s)" "$stage" >> /evidence/stages.txt
    xwininfo -root -tree >"/evidence/windows-$stage.txt" || true
    cp /tmp/fb/Xvfb_screen0 "/evidence/$stage.xwd"
}

page_button() {
    local label=$1
    local button
    for i in {1..15}; do
        button=""
        while IFS= read -r line; do
            if [[ "$line" == *\""$label"\"* && "$line" =~ (0x[0-9a-fA-F]+).*172x30\+0\+[0-9]+[[:space:]]+\+86\+[1-9][0-9]+ ]]; then
                button=${BASH_REMATCH[1]}
                break
            fi
        done < <(xwininfo -root -tree 2>/dev/null)
        [[ -n "$button" ]] && break
        sleep 1
    done
    [[ -n "$button" ]] || return 1
    xdotool mousemove --window "$button" 60 15 click 1
    xdotool mousemove 84 700
}

# Both the full app and the private guest have started. The default connected
# CONFIG menu requires completed parameter loading before the baseline is taken.
sleep 5
if [[ "$USE_COPTER" == 1 ]]; then
    for ((i=0;i<150;i++)); do
        if grep -Fq 'get kCmdBurstReadFile @PARAM' /evidence/release.log && ! xdotool search --onlyvisible --name '^Getting Params' >/dev/null 2>&1; then break; fi
        sleep 2
    done
    sleep 4
fi
capture_stage startup
xdotool mousemove 256 120 click 1
sleep 12
capture_stage config
page_button "Planner" || { echo "missing Planner" > /evidence/outcome.txt; exit 0; }
sleep 10
if [[ "$USE_COPTER" == 1 ]]; then
    for ((i=0;i<100;i++)); do
        cp /tmp/fb/Xvfb_screen0 /evidence/probe.xwd.next
        mv /evidence/probe.xwd.next /evidence/probe.xwd
        [[ -e /evidence/layout-ready ]] && break
        sleep 2
    done
    if [[ ! -e /evidence/layout-ready ]]; then
        echo "Planner layout did not reach the observed paint state" > /evidence/outcome.txt
        capture_stage planner-unready
        exit 0
    fi
fi
capture_stage planner
[[ ! -f /opt/mp/custom.displayview ]]
cp /evidence/custom.displayview /opt/mp/custom.displayview
# The prior disconnected CONFIG screen locates Layout at x=365..503, y=597..617.
# The adjacent Theme control is one full row above it.
xdotool mousemove 493 606 click 1
sleep 1
capture_stage choices
if [[ "$USE_COPTER" == 1 ]]; then
    for ((i=0;i<60;i++)); do
        cp /tmp/fb/Xvfb_screen0 /evidence/dropdown.xwd.next
        mv /evidence/dropdown.xwd.next /evidence/dropdown.xwd
        [[ -e /evidence/options-ready ]] && break
        sleep 1
    done
    if [[ ! -e /evidence/options-ready ]]; then
        echo "Custom dropdown list did not paint" > /evidence/outcome.txt
        capture_stage dropdown-unready
        exit 0
    fi
    xdotool mousemove 397 657 click 1
    for ((i=0;i<100;i++)); do
        grep -Fq 'LEAVE: MissionPlanner.Utilities.DisplayViewExtensions:Custom' /evidence/release.log && break
        sleep 1
    done
    if ! grep -Fq 'LEAVE: MissionPlanner.Utilities.DisplayViewExtensions:Custom' /evidence/release.log; then
        echo "Custom selection did not reach the layout handler" > /evidence/outcome.txt
        capture_stage custom-unready
        exit 0
    fi
else
    xdotool key End Return
fi
xdotool mousemove 84 700
sleep 4
capture_stage custom
if [[ "$USE_COPTER" == 1 ]]; then
    xdotool mousemove 111 119 click 1
    for ((i=0;i<40;i++)); do
        tree=$(xwininfo -root -tree 2>/dev/null || true)
        if [[ "$tree" == *'"DISARMED"'* ]]; then break; fi
        sleep 1
    done
    sleep 6
    count_before=$(grep -cF 'TotalReceived 1431 TotalReported 1431' /evidence/release.log || true)
    for ((retry=0;retry<3;retry++)); do
        xdotool mousemove 257 119 click 1
        xdotool mousemove 84 700
        for ((i=0;i<25;i++)); do
            count_now=$(grep -cF 'TotalReceived 1431 TotalReported 1431' /evidence/release.log || true)
            [[ "$count_now" -gt "$count_before" ]] && break
            sleep 1
        done
        [[ "$count_now" -gt "$count_before" ]] && break
    done
    sleep 16
    capture_stage custom-menu
    for name in standard advanced; do
        if [[ "$name" == standard ]]; then title='Standard Params'; else title='Advanced Params'; fi
        if ! page_button "$title"; then
            echo "missing menu $title" >>/evidence/outcome.txt
            continue
        fi
        sleep 5
        capture_stage "$name-early"
        sleep 40
        capture_stage "$name"
        sleep 55
        capture_stage "$name-final"
    done
fi
echo "finished" >> /evidence/outcome.txt
