"""Run from Ubuntu-E using the archived loopback-only, connected Copter baseline."""
from pathlib import Path
import gzip
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE = REPO / "gui-original-copter-sensor-options"
WORK = Path("/tmp/mission-planner-original-gui-nov21")


def run():
    capture = (BASE / "capture.sh").read_text().split("# An operator reads")[0]
    capture = capture.replace('Xvfb "$DISPLAY" -screen',
                              'mkdir -p /tmp/framebuffer\nXvfb "$DISPLAY" -fbdir /tmp/framebuffer -screen')
    capture = capture.replace('xwd -silent -root -out', 'cp /tmp/framebuffer/Xvfb_screen0')
    capture = capture.replace('i<100;i++', 'i<220;i++')
    # A child window can be destroyed while xwininfo recursively walks the starting GUI.
    old = 'xwininfo -root -tree > "/evidence/windows-$1.txt"'
    assert capture.count(old) == 1
    capture = capture.replace(old, 'for attempt in {1..6}; do ' + old + ' && break; sleep 1; done')
    names = ("MissionPlanner.Controls.BackstageView.BackstageView:ActivatePage",
             "MissionPlanner.Controls.BackstageView.BackstageViewButton:set_IsSelected",
             "MissionPlanner.Controls.BackstageView.BackstageViewButton:OnPaint",
             "MissionPlanner.GCSViews.ConfigurationView.ConfigMandatory:Activate",
             "MissionPlanner.GCSViews.ConfigurationView.ConfigADSB:Activate",
             "MissionPlanner.GCSViews.ConfigurationView.ConfigADSB:BindParamList",
             "MissionPlanner.Controls.BackstageView.BackstageView:lnkButton_DoubleClick")
    command = "mono --interp MissionPlanner.exe"
    assert capture.count(command) == 1
    capture = capture.replace(command, "mono --interp --debug --trace=" + ",".join("M:"+n for n in names) + " MissionPlanner.exe")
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
    for pattern in ("observation.log", "release.log", "initial-user-config.xml", "thread-identity.txt", "samples-*.tsv", "copter.log", "geometry-*.txt", "windows-*.txt", "capture.sh"):
        for path in guest.glob(pattern):
            shutil.copyfile(path, HERE / path.name)
    for path in guest.glob("*.xwd"):
        if path.stat().st_size and path.stem != "screen-startup":
            subprocess.run(["convert", path, HERE / (path.stem + ".png")], check=True)
    for log in (guest / "telemetry").glob("*.tlog"):
        with log.open("rb") as source, gzip.open(HERE / "vehicle.tlog.gz", "wb") as dest:
            shutil.copyfileobj(source, dest)
    result.check_returncode()


if __name__ == "__main__":
    run()
