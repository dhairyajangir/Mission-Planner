# File-open is logged before the synchronous heartbeat read. Wait for the Quick
# page itself to paint before navigating tabs. This BGRX pixel is the empty tile.
for second in {1..90}; do
    sample=$(od -An -N3 -tx1 -j $((3232+440*5120+110*4)) /tmp/fb/Xvfb_screen0 | tr -d ' \n')
    [[ "$sample" == 282726 ]] && break
    sleep 1
done
echo "Initial Quick tile BGR=$sample"
cp /tmp/fb/Xvfb_screen0 /evidence/settled.xwd
[[ "$sample" == 282726 ]]
xdotool windowfocus --sync "$main"
xdotool mousemove 375 385 click --repeat 16 1
sleep 1
for move in 0 1 2 3 4; do
    if ((move > 0)); then xdotool mousemove 358 385 click 1; sleep .4; fi
    for target in 112 168 218 271 320; do
        xdotool mousemove "$target" 398 click 1
        sleep 1
        xwininfo -root -tree >"/evidence/windows-tab-$move-$target.txt"
        cp /tmp/fb/Xvfb_screen0 "/evidence/tab-$move-$target.xwd"
        play=$(xdotool search --onlyvisible --name '^(Play|Play/Pause)$' | head -1) || :
        pause=$(xdotool search --onlyvisible --name '^Pause$' | head -1) || :
        if [[ "$play" =~ ^[0-9]+$ || "$pause" =~ ^[0-9]+$ ]]; then break 2; fi
    done
done
echo "Window names on selected Telemetry Logs tab: Play=$play Pause=$pause"
if [[ "$play" =~ ^[0-9]+$ ]]; then
    xdotool mousemove --window "$play" 15 10 click 1
    echo 'Clicked actual Telemetry Logs Play button'
elif [[ "$pause" =~ ^[0-9]+$ ]]; then
    echo 'Playback already reports Pause'
else
    echo 'Playback button not identified'; exit 3
fi
date -u +%s.%N > /evidence/play-utc
sleep 1
cp /tmp/fb/Xvfb_screen0 /evidence/started.xwd
xwininfo -root -tree >/evidence/windows-started.txt
xdotool mousemove 358 385 click --repeat 16 1
xdotool mousemove 105 397 click 1
sleep 1
for i in {0..51}; do
    printf '%d,%s\n' "$i" "$(date -u +%s.%N)" >>/evidence/times.csv
    cp /tmp/fb/Xvfb_screen0 "/evidence/frames/$i.xwd"
    sleep 2
done
xwininfo -root -tree >/evidence/windows.txt
