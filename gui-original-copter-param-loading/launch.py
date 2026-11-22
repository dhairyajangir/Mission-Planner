"""Run one stock GUI inside the existing local Mono, Xvfb and Copter sandbox."""
from pathlib import Path
import gzip
import json
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "research-tools/observe-original-copter-sensors.sh"
capture = (ROOT / "gui-original-copter-sensors/capture.sh").read_text()
capture = capture.split("if [[ \"${SKIP_STARTUP_PLUGINS:-0}\" == 1 ]]; then\n    sleep 38")[0]
capture = capture.replace("mono MissionPlanner.exe", "mono --interp MissionPlanner.exe")
capture = capture.replace("    sitl_pid=$!", """    sitl_pid=$!
    /observer/partial_link >/evidence/link.log 2>&1 &
    observer_pid=$!""")
capture = capture.replace('"Port":5760', '"Port":5765')
capture = capture.replace("            printf '<AutoConnect>", """            printf '<Params_BG>true</Params_BG><UseMavFtpParams>false</UseMavFtpParams>\\n'
            printf '<AutoConnect>""")
capture += """
for ((n=0;n<180;n++)); do
    if grep -q 'forward PARAM_VALUE' /evidence/link.log && grep -q 'appload time' /evidence/release.log; then break; fi
    sleep 1
done
sleep 6
snapshot before-setup
xdotool mousemove 207 116 click 1
sleep 3
snapshot setup
xdotool mousemove 153 168 click 1
sleep 3
snapshot first-entry
mkdir -p /evidence/telemetry
find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \\;
"""
if capture.count("snapshot before-setup") != 1 or "for ((step=" in capture:
    raise RuntimeError("capture script shape changed")
script = BASE.read_text().replace('    guest_inputs=(--tmpfs /sim', '''    cc -std=gnu11 -Wall -Wextra -Werror -O2 -static "$repo/gui-original-copter-param-loading/partial_link.c" -o "$observer/partial_link"
    guest_inputs=(--tmpfs /sim''')
tag = 'cp "$evidence/capture.sh" "$out/capture.sh"'
assert tag in script
script = script.replace(tag, 'cat >"$out/capture.sh" <<\'GUEST_CAPTURE\'\n' + capture.rstrip() + '\nGUEST_CAPTURE')
run = subprocess.Popen(["bash", "-c", script, str(BASE), "--copter"], stdout=subprocess.PIPE, text=True)
location = run.stdout.readline().strip()
print(location, flush=True)
guest = Path(location.removeprefix("Observation directory "))
if guest.parent != Path("/tmp/mission-planner-original-gui-nov21/results"):
    raise RuntimeError("No guest observation directory")
if run.wait() != 0:
    raise RuntimeError("Guest returned an error. " + str(guest))
for tag in ("before-setup", "setup", "first-entry"):
    subprocess.run(["convert", str(guest / ("screen-" + tag + ".xwd")), str(HERE / (tag + ".png"))], check=True)
    shutil.copyfile(guest / ("windows-" + tag + ".txt"), HERE / ("windows-" + tag + ".txt"))
for name in ("observation.log", "release.log", "link.log", "copter.log", "initial-user-config.xml", "capture.sh"):
    shutil.copyfile(guest / name, HERE / name)
for telemetry in (guest / "telemetry").glob("*.tlog"):
    with telemetry.open("rb") as src, gzip.open(HERE / "vehicle.tlog.gz", "wb") as out:
        shutil.copyfileobj(src, out)
subprocess.run([sys.executable, str(ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py"), str(ROOT / "mission-planner-portable.zip"), (guest / "extracted-path.txt").read_text().strip(), str(HERE / "archive-comparison.json")], check=True)
