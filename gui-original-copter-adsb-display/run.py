"""Run from Ubuntu-E using the archived loopback-only, connected Copter baseline."""
from pathlib import Path
import gzip
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
BASE = REPO / "gui-original-copter-sensor-options"
WORK = Path("/tmp/mission-planner-original-gui-nov21")


def run():
    capture = (BASE / "capture.sh").read_text().split("# An operator reads")[0]
    capture = capture.replace('Xvfb "$DISPLAY" -screen',
                              'mkdir -p /tmp/framebuffer\nXvfb "$DISPLAY" -fbdir /tmp/framebuffer -screen')
    capture = capture.replace('xwd -silent -root -out', 'cp /tmp/framebuffer/Xvfb_screen0')
    capture = capture.replace('i<100;i++', 'i<220;i++')
    launcher = REPO / "research-tools/observe-original-copter-sensors.sh"
    script = launcher.read_text()
    marker = 'cp "$evidence/capture.sh" "$out/capture.sh"'
    assert script.count(marker) == 1
    with tempfile.TemporaryDirectory(prefix="adsb-launch-", dir=WORK) as temp:
        stage = Path(temp)
        (stage / "capture.sh").write_text(capture + (HERE / "actions.sh").read_text())
        command = 'cp ' + shlex.quote(str(stage / "capture.sh")) + ' "$out/capture.sh"\nprintf "%s" "$out" >' + shlex.quote(str(stage / "out"))
        result = subprocess.run(["bash", "-c", script.replace(marker, command), str(launcher), "--copter"])
        guest = Path((stage / "out").read_text())
    app = Path((guest / "extracted-path.txt").read_text().strip())
    subprocess.run([sys.executable, REPO / "gui-original-mono-evidence-20261122/runtime/compare_archive.py",
                    REPO / "mission-planner-portable.zip", app, HERE / "archive-comparison.json"], check=True)
    for name in ("observation.log", "release.log", "initial-user-config.xml", "visibility.txt"):
        if (guest / name).exists():
            shutil.copyfile(guest / name, HERE / name)
    for label in ("mandatory", "adsb", "resized"):
        frame = guest / f"screen-{label}.xwd"
        if frame.exists():
            subprocess.run(["convert", frame, HERE / f"{label}.png"], check=True)
            shutil.copyfile(guest / f"windows-{label}.txt", HERE / f"windows-{label}.txt")
    for log in (guest / "telemetry").glob("*.tlog"):
        with log.open("rb") as source, gzip.open(HERE / "vehicle.tlog.gz", "wb") as dest:
            shutil.copyfileobj(source, dest)
    result.check_returncode()


if __name__ == "__main__":
    run()
