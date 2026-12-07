"""Run the private stock GUI and a pre-seeded, disarmed Copter with isolated loopback only."""
from pathlib import Path
import hashlib
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "research-tools/observe-original-copter-sensors.sh"
FIXTURE = ROOT / "sitl-evidence/command-ack-mavproxy_mission_normal_retry/eeprom.bin"
assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == "29182d3244341fec48b83471378dafd2e4333f1dd0426c6c2e4c6d5cc94d2b6e"


def frame(sequence, message_id, body, extra):
    header = bytes([len(body), sequence, 245, 190, message_id])
    crc = 0xffff
    for b in header + body + bytes([extra]):
        mixed = b ^ (crc & 255)
        mixed ^= (mixed << 4) & 255
        crc = (crc >> 8) ^ (mixed << 8) ^ (mixed << 3) ^ (mixed >> 4)
    return bytes([254]) + header + body + struct.pack("<H", crc)


packets = {"list": frame(0, 43, bytes([1,1]), 132)}
for seq in (0, 1):
    packets["item"+str(seq)] = frame(seq + 1, 51, struct.pack("<HBB", seq, 1, 1), 196)
packets["ack"] = frame(3, 47, bytes([1, 1, 0]), 153)
for name, packet in packets.items():
    (HERE / ("request-" + name + ".bin")).write_bytes(packet)

capture = (ROOT / "gui-original-copter-sensors/capture.sh").read_text()
capture = capture.replace('    (cd /sim && exec ./arducopter', '    cp /observer/eeprom.bin /sim/eeprom.bin\n    sha256sum /sim/eeprom.bin\n    (cd /sim && exec ./arducopter')
capture = capture.replace("mono MissionPlanner.exe", "mono --interp MissionPlanner.exe")
driver = """mission_read() {
    exec 7<>/dev/tcp/127.0.0.1/5762
    timeout 16 cat <&7 >/evidence/independent.bin &
    listen_pid=$!
    sleep 1
    for name in list item0 item1 ack; do
        cat "/observer/request-$name.bin" >&7
        sleep 2
    done
    wait "$listen_pid" || [[ $? == 124 ]]
    exec 7>&-
}
"""
capture = capture.replace("snapshot() {", driver + "snapshot() {")
capture = capture.replace('    snapshot "$label"', '    if [[ "$label" == independent ]]; then mission_read; fi\n    snapshot "$label"')
script = BASE.read_text()
marker = '    guest_inputs=(--tmpfs /sim'
assert marker in script
script = script.replace(marker, '    cp "$repo/sitl-evidence/command-ack-mavproxy_mission_normal_retry/eeprom.bin" "$observer/eeprom.bin"\n    cp "$repo/gui-original-copter-plan-download"/request-*.bin "$observer/"\n' + marker)
marker = 'cp "$evidence/capture.sh" "$out/capture.sh"'
assert marker in script
script = script.replace(marker, 'cat >"$out/capture.sh" <<\'GUEST_CAPTURE\'\n' + capture.rstrip() + '\nGUEST_CAPTURE')
subprocess.run(["bash", "-c", script, str(BASE), "--copter"], check=True)
