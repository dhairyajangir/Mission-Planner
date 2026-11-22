"""Prepare a private original-release guest and a read-only second simulator connection."""
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
base = REPO / "research-tools/observe-original-copter-sensors.sh"
capture = (REPO / "gui-original-copter-sensors/capture.sh").read_text()
capture = capture.replace("mono MissionPlanner.exe", "mono --interp MissionPlanner.exe")
header = bytes([20, 0, 245, 190, 20])
body = struct.pack("<hBB16s", -1, 1, 1, b"NTF_LED_BRIGHT")
crc = 0xffff
for byte in header + body + bytes([214]):
    t = (crc & 255) ^ byte
    t ^= (t << 4) & 255
    crc = (crc >> 8) ^ (t << 8) ^ (t << 3) ^ (t >> 4)
request = bytes([254]) + header + body + struct.pack("<H", crc)
escaped = "".join("\\x%02x" % b for b in request)
sensor = '''read_led() {
    local label=$1
    if [[ -z ${secondary_up:-} ]]; then
        exec 7<>/dev/tcp/127.0.0.1/5762
        secondary_up=1
    fi
    timeout 1 cat <&7 >/dev/null || [[ $? == 124 ]]
    timeout 5 cat <&7 >"/evidence/led-$label.bin" &
    sample_pid=$!
    sleep 0.4
    cat /evidence/read-request.bin >&7
    sleep 2
    cat /evidence/read-request.bin >&7
    wait "$sample_pid" || [[ $? == 124 ]]
}
'''
capture = capture.replace("snapshot() {", "printf '%b' '"+escaped+"' >/evidence/read-request.bin\n"+sensor+"snapshot() {")
capture = capture.replace('    xwininfo -root -tree > "/evidence/windows-$1.txt"', '''    for j in {1..10}; do
        xwininfo -root -tree > "/evidence/windows-$1.txt" && break
        sleep 2
    done''')
old = '    xdotool mousemove "$x" "$y" click 1\n    sleep 4'
new = '''    case "$label" in
        filter-*) xdotool mousemove "$x" "$y" click 1 key ctrl+a
                  xdotool type --clearmodifiers --delay 90 'NTF_LED_BRIGHT' ;;
        draft-two|draft-three)
                  xdotool mousemove "$x" "$y" click --repeat 2 1
                  sleep 0.4
                  xdotool key ctrl+a
                  if [[ "$label" == draft-two ]]; then xdotool type 2; else xdotool type 3; fi
                  xdotool key Return ;;
        *) xdotool mousemove "$x" "$y" click 1 ;;
    esac
    sleep 5
    case "$label" in
       filter-initial|draft-two|filter-reopened|filter-restored|draft-three|saved-two|saved-three)
         read_led "$label" ;;
    esac'''
assert capture.count(old) == 1
capture = capture.replace(old, new)
script = base.read_text()
copy = 'cp "$evidence/capture.sh" "$out/capture.sh"'
assert script.count(copy) == 1
script = script.replace(copy, 'cat >"$out/capture.sh" <<\'GUEST_CAPTURE\'\n'+capture+'\nGUEST_CAPTURE')
subprocess.run(["bash", "-c", script, str(base), "--copter"], check=True)
