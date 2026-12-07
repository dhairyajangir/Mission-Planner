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
DEST = HERE / "connected"
DEST.mkdir(exist_ok=True)
capture = (HERE / "capture_connected.sh").read_text()
script = BASE.read_text().replace('    guest_inputs=(--tmpfs /sim', '''    cc -std=gnu11 -Wall -Wextra -Werror -O2 -static "$repo/gui-original-copter-param-retry/retry_link.c" -o "$observer/partial_link"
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
for name in ("observation.log", "release.log", "link.log", "copter.log", "initial-user-config.xml", "capture.sh", "events.txt"):
    if (guest / name).exists():
        shutil.copyfile(guest / name, DEST / name)
for binary in guest.glob("*.bin"):
    with binary.open("rb") as src, gzip.open(DEST / (binary.name + ".gz"), "wb") as out:
        shutil.copyfileobj(src, out)
for telemetry in (guest / "telemetry").glob("*.tlog"):
    with telemetry.open("rb") as src, gzip.open(DEST / "vehicle.tlog.gz", "wb") as out:
        shutil.copyfileobj(src, out)
subprocess.run([sys.executable, str(ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py"), str(ROOT / "mission-planner-portable.zip"), (guest / "extracted-path.txt").read_text().strip(), str(DEST / "archive-comparison.json")], check=True)
sys.exit(status)
