menu_row() {
    local title="$1" item x y line
    for ((s=0; s<64; s++)); do
        while read -r item; do
            [[ -n "$item" ]] || continue
            x=-1
            y=-1
            while IFS= read -r line; do
                case "$line" in
                    *"Absolute upper-left X:"*) x=${line##* };;
                    *"Absolute upper-left Y:"*) y=${line##* };;
                esac
            done < <(xwininfo -id "$item")
            if ((x == 86 && y >= 180 && y <= 631)); then
                row_y=$((y+15))
                return 0
            fi
        done < <(xdotool search --name "^[[:space:]]+$title$" || true)
        xdotool mousemove 250 650 click 1
        sleep 0.3
    done
    snapshot menu-blocked
    return 1
}
menu_row 'Bluetooth Setup'
xdotool mousemove 1245 765
snapshot link-menu
act 145 "$row_y" bluetooth
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigHWBT Bluetooth Setup'
sleep 3
xdotool mousemove 1245 765
snapshot bluetooth
menu_row 'ESP8266 Setup'
act 145 "$row_y" esp8266
wait_log 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigHWESP8266 ESP8266 Setup'
sleep 3
xdotool mousemove 1245 765
snapshot esp8266
sleep 8
date -u
