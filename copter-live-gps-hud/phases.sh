phase() {
    local label=$1
    for ((attempt=0;attempt<100;attempt++)); do
        [[ -e "/evidence/$label" ]] && break
        if ! kill -0 "$observer_pid" 2>/dev/null; then
            [[ -e "/evidence/$label" ]] || return 1
        fi
        sleep 1
    done
    [[ -e "/evidence/$label" ]] || return 1
    sleep 2
    printf "%s %s\n" "$(date +%s%6N)" "$label" >> /evidence/frame-times.txt
    snapshot "$label"
}
phase baseline
touch /evidence/inject-loss
phase loss
touch /evidence/inject-restore
phase recovery
wait "$observer_pid"

