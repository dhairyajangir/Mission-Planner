# Operator loop: an operator reads each capture before writing the next /evidence/action-N file.
# Line format: "click X Y label" | "dclick X Y label" | "type TEXT label" | "key KEYS label" | "snap - label" | "done".
for ((step=1;step<=60;step++)); do
    for ((poll=0;poll<900;poll++)); do
        [[ -e "/evidence/action-$step" ]] && break
        kill -0 "$app_pid" 2>/dev/null || exit 2
        sleep 1
    done
    [[ -e "/evidence/action-$step" ]] || break
    read -r verb arg rest < "/evidence/action-$step"
    [[ "$verb" != done ]] || break
    printf '%s: step %s %s %s %s\n' "$(date -u +%FT%TZ)" "$step" "$verb" "$arg" "$rest"
    case "$verb" in
        click|dclick)
            read -r y label <<< "$rest"
            [[ "$arg" =~ ^[0-9]{1,4}$ && "$y" =~ ^[0-9]{1,3}$ && "$label" =~ ^[a-z0-9-]+$ ]]
            if [[ "$verb" == click ]]; then xdotool mousemove "$arg" "$y" click 1
            else xdotool mousemove "$arg" "$y" click --repeat 2 1; fi ;;
        type)
            label="$rest"; [[ "$arg" =~ ^[0-9.-]+$ && "$label" =~ ^[a-z0-9-]+$ ]]
            xdotool type "$arg" ;;
        key)
            label="$rest"; [[ "$arg" =~ ^[A-Za-z0-9_+]+$ && "$label" =~ ^[a-z0-9-]+$ ]]
            xdotool key "$arg" ;;
        snap)
            label="$rest"; [[ "$label" =~ ^[a-z0-9-]+$ ]] ;;
        *) echo "unknown verb $verb"; continue ;;
    esac
    sleep 4
    snapshot "$label"
done
mkdir -p /evidence/telemetry
find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \;
date -u
