    if [[ "$label" == battery-filter ]]; then
        xdotool key --clearmodifiers ctrl+a
        xdotool type --clearmodifiers --delay 90 BATT_LOW_
        sleep 5
    elif [[ "$label" == action-filter ]]; then
        xdotool key --clearmodifiers ctrl+a
        xdotool type --clearmodifiers --delay 90 BATT_FS_LOW_ACT
        sleep 5
    fi
