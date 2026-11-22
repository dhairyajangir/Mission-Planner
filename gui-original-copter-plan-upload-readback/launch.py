"""Use the archived read-only observer in a fresh, isolated local GUI and SITL namespace."""
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PREVIOUS = ROOT / "gui-original-copter-plan-download"
BASE = ROOT / "research-tools/observe-original-copter-sensors.sh"
script = BASE.read_text()
marker = '    guest_inputs=(--tmpfs /sim'
assert marker in script
script = script.replace(marker, '    cp "$repo/sitl-evidence/command-ack-mavproxy_mission_normal_retry/eeprom.bin" "$observer/eeprom.bin"\n    cp "$repo/gui-original-copter-plan-download"/request-*.bin "$observer/"\n' + marker)
capture = (PREVIOUS / "capture.sh").read_text()
capture = capture.replace('    xdotool mousemove "$x" "$y" click 1', '    if [[ "$label" != settled && "$label" != independent && "$label" != ready ]]; then xdotool mousemove "$x" "$y" click 1; fi')
marker = 'cp "$evidence/capture.sh" "$out/capture.sh"'
assert marker in script
script = script.replace(marker, 'cat >"$out/capture.sh" <<\'GUEST_CAPTURE\'\n' + capture + '\nGUEST_CAPTURE')
script = script.replace("--setenv DISPLAY :29", "--setenv DISPLAY :57")
subprocess.run(["bash", "-c", script, str(BASE), "--copter"], check=True)
