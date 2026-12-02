    if [[ "$label" == tabs ]]; then
        xdotool mousemove 376 385 click --repeat 20 --delay 80 1
        snapshot tabs
        continue
    fi
    if [[ "$label" == start-and-interrupt ]]; then
        printf '%s: starting download via click (%s,%s)\n' "$(date -u +%FT%TZ)" "$x" "$y"
        xdotool mousemove "$x" "$y" click 1
        sleep 1
        snapshot before-interruption
        printf '%s: stopping the fixture Copter\n' "$(date -u +%FT%TZ)"
        kill -TERM "$sitl_pid"
        wait "$sitl_pid" || true
        sleep 6
        snapshot start-and-interrupt
        continue
    fi
    if [[ "$x" == 1280 && "$label" == interrupted ]]; then
        printf '%s: stopping the fixture Copter\n' "$(date -u +%FT%TZ)"
        kill -TERM "$sitl_pid"
        wait "$sitl_pid" || true
        sleep 8
        snapshot interrupted
        continue
    fi
