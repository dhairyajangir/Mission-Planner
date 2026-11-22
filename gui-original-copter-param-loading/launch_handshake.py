"""Retry the original UI observation with the archived successful manual launch path."""
from pathlib import Path
import gzip
import os
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "research-tools/observe-original-copter-sensors.sh"
DEST = HERE / "handshake"
DEST.mkdir(exist_ok=True)
capture = (ROOT / "gui-original-copter-air-flow/settled/capture.sh").read_text()
capture = capture.split("wait_id 'ArduCopter V4.8.0-dev'")[0]
capture = capture.replace("    sitl_pid=$!", """    sitl_pid=$!
    /observer/partial_link >/evidence/link.log 2>&1 &
    observer_pid=$!""")
capture = capture.replace("<AutoConnect>[]</AutoConnect>", "<Params_BG>true</Params_BG><UseMavFtpParams>false</UseMavFtpParams><AutoConnect>[]</AutoConnect>")
capture = capture.replace("xdotool type '5760'", "xdotool type '5765'")
capture += """
wait_id 'ArduCopter V4.8.0-dev'
for ((n=0;n<75;n++)); do
    if grep -q 'forward PARAM_VALUE' /evidence/link.log; then break; fi
    sleep 1
done
snapshot connected
if grep -q 'forward PARAM_VALUE' /evidence/link.log; then
    act 207 116 setup
    sleep 8
    snapshot setup
    if grep -q 'InitialSetup' /evidence/release.log; then
        act 152 161 first-entry
        sleep 4
        snapshot first-entry
    fi
fi
mkdir -p /evidence/telemetry
find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \\;
"""
script = BASE.read_text().replace('    guest_inputs=(--tmpfs /sim', '''    cc -std=gnu11 -Wall -Wextra -Werror -O2 -static "$repo/gui-original-copter-param-loading/handshake_link.c" -o "$observer/partial_link"
    guest_inputs=(--tmpfs /sim''')
tag = 'cp "$evidence/capture.sh" "$out/capture.sh"'
assert tag in script
script = script.replace(tag, 'cat >"$out/capture.sh" <<\'GUEST_CAPTURE\'\n' + capture.rstrip() + '\nGUEST_CAPTURE')
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
run = subprocess.Popen(["bash", "-c", script, str(BASE), "--copter"], stdout=subprocess.PIPE, text=True)
location = run.stdout.readline().strip()
print(location, flush=True)
guest = Path(location.removeprefix("Observation directory "))
if guest.parent != Path("/tmp/mission-planner-original-gui-nov21/results"):
    raise RuntimeError("No guest observation directory")
status = run.wait()
for raw in guest.glob("screen-*.xwd"):
    subprocess.run(["convert", str(raw), str(DEST / (raw.stem.removeprefix("screen-") + ".png"))], check=True)
for file in guest.glob("windows-*.txt"):
    shutil.copyfile(file, DEST / file.name)
for name in ("observation.log", "release.log", "link.log", "copter.log", "initial-user-config.xml", "capture.sh"):
    shutil.copyfile(guest / name, DEST / name)
for binary in guest.glob("*.bin"):
    with binary.open("rb") as src, gzip.open(DEST / (binary.name + ".gz"), "wb") as out:
        shutil.copyfileobj(src, out)
for telemetry in (guest / "telemetry").glob("*.tlog"):
    with telemetry.open("rb") as src, gzip.open(DEST / "vehicle.tlog.gz", "wb") as out:
        shutil.copyfileobj(src, out)
subprocess.run([sys.executable, str(ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py"), str(ROOT / "mission-planner-portable.zip"), (guest / "extracted-path.txt").read_text().strip(), str(DEST / "archive-comparison.json")], check=True)
sys.exit(status)
