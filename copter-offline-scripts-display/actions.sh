wait_window() {
    local target="$1" xid
    for ((tick=0; tick<60; tick++)); do
        xid=$(xdotool search --onlyvisible --name "$target" 2>/dev/null | head -1 || true)
        if [[ -n "$xid" ]]; then printf '%s' "$xid"; return 0; fi
        kill -0 "$app_pid" || return 1
        sleep 1
    done
    return 1
}
grep -Fq 'appload time' /evidence/release.log
main=$(wait_window '^Mission Planner')
xdotool windowfocus "$main"
select=$(wait_window '^Select Script$')
echo 'Opened DATA with the Scripts tab in its saved tab list'
snapshot scripts
xdotool mousemove --window "$select" 18 8 click 1
wait_window '^Open' >/dev/null
echo 'Opened script picker'
sleep 2
snapshot picker
xdotool type --clearmodifiers /opt/mp/Scripts/datetime.py
xdotool key --clearmodifiers Return
wait_window 'Selected Script: .*datetime.py$' >/dev/null
sleep 3
snapshot selected
# This shipped file only refers to the time and prints text. Pin its actual bytes before running.
sha256sum -c <<< 'd6654fcdf1521802d75cd596df2c7285d22e427d2e1356dc265d416e3006221c  /opt/mp/Scripts/datetime.py'
button=$(wait_window '^Run Script$')
xdotool mousemove --window "$button" 20 8 click 1
echo 'Clicked Run Script once with stock datetime.py selected'
sleep 12
snapshot result
sleep 10
snapshot settled
