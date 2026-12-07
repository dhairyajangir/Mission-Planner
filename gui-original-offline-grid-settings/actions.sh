for ((n=1;n<=32;n++)); do
    for ((poll=0;poll<400;poll++)); do
        [[ -f /tmp/observer/step-$n ]] && break
        kill -0 "$app_pid" || exit 2
        sleep 0.5
    done
    [[ -f /tmp/observer/step-$n ]] || exit 3
    read -r kind a b label < "/tmp/observer/step-$n"
    label=${label%$'\r'}
    printf '%s %s %s %s\n' "$kind" "$a" "$b" "$label" >>/evidence/actions.tsv
    case "$kind" in
        left|right|hover)
            [[ "$a" =~ ^[0-9]{1,4}$ && "$b" =~ ^[0-9]{1,3}$ && "$a" -lt 1280 && "$b" -lt 800 ]]
            xdotool mousemove "$a" "$b"
            if [[ "$kind" == left ]]; then xdotool click 1; elif [[ "$kind" == right ]]; then xdotool click 3; fi ;;
        path) xdotool type --clearmodifiers '/evidence/example.poly' ;;
        key) [[ "$a" == Return || "$a" == Escape || "$a" == ctrl+a ]]; xdotool key --clearmodifiers "$a" ;;
        finish) break ;;
        *) exit 4 ;;
    esac
    [[ "$label" =~ ^[a-z0-9-]+$ ]]
    sleep 2
    snapshot "$label"
done
