grep -Fq 'appload time' /evidence/release.log
record_state() {
    local p path
    find /home/test -type f -ipath '*/sitl/*' -printf '%P\n' | sort >"/evidence/$1-cache.txt"
    : >"/evidence/$1-processes.txt"
    for path in /proc/[0-9]*/comm; do
        read -r p <"$path" 2>/dev/null || continue
        echo "$p" >>"/evidence/$1-processes.txt"
    done
}
record_state before
echo 'Clicked SIMULATION toolbar once.'
xdotool mousemove 329 116 click 1
sleep 5
snapshot simulation
sleep 10
snapshot settled
record_state after
echo 'Finished observation with no input to the Simulation page.'
