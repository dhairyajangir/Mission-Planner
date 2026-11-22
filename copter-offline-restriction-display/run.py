"""Capture the stock disconnected Flight Data window with two local data fixtures."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = Path("/tmp/mission-planner-original-gui-nov21")
GUEST = WORK / "root"


def capture(case, out):
    with tempfile.TemporaryDirectory(prefix="restriction-display-", dir=WORK) as temp:
        app = Path(temp) / "app"
        evidence = Path(temp) / "capture"
        app.mkdir()
        evidence.mkdir()
        with ZipFile(ROOT / "mission-planner-portable.zip") as release:
            for member in release.namelist():
                if not member.lower().startswith("nofly/"):
                    release.extract(member, app)
        restriction_data = app / "NoFly"
        restriction_data.mkdir(exist_ok=True)
        if case == "synthetic":
            with ZipFile(restriction_data / "synthetic.kmz", "w") as archive:
                archive.write(HERE / "synthetic.kml", "synthetic.kml")
        assert hashlib.sha256((app / "MissionPlanner.exe").read_bytes()).hexdigest() == "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
        prior = (ROOT / "gui-original-offline-grid-settings/capture.sh").read_text()
        script = prior.split("sleep 6\nsnapshot startup")[0]
        script = script.replace('<Config><DisabledPlugins>', '<Config><maplast_lat>0.25</maplast_lat><maplast_lng>0.25</maplast_lng><maplast_zoom>12</maplast_zoom><DisabledPlugins>')
        expression = ",".join("M:" + name for name in [
            "MissionPlanner.NoFly.NoFly:Scan", "MissionPlanner.NoFly.NoFly:LoadNoFly",
            "MissionPlanner.GCSViews.FlightData:NoFly_NoFlyEvent",
            "GMap.NET.WindowsForms.GMapPolygon:.ctor", "MissionPlanner.NoFly.NoFly:processKML"])
        script = script.replace("mono --interp MissionPlanner.exe", f"mono --interp --trace={expression} MissionPlanner.exe")
        script += """
for ((n=0;n<50;n++)); do
    if grep -Fq 'LEAVE:' /evidence/release.log && grep -Fq 'NoFly_NoFlyEvent' /evidence/release.log; then break; fi
    sleep 0.5
done
sleep 5
snapshot flight-data
xdotool mousemove 1175 181 click 1
xdotool mousemove 1185 678
sleep 4
snapshot zoomed
grep -E '(ENTER:|LEAVE:).*(NoFly:Scan|NoFly:LoadNoFly|FlightData:NoFly_NoFlyEvent|NoFly:processKML|GMapPolygon:.ctor).*' /evidence/release.log > /evidence/methods.txt || true
cat /proc/net/dev > /evidence/interfaces.txt
"""
        (evidence / "capture.sh").write_text(script)
        # Mono used this CPU-affinity workaround for prior captures on this host.
        os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
        cmd = [GUEST / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--cap-drop", "ALL", "--clearenv",
               "--ro-bind", GUEST, "/", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home/test",
               "--tmpfs", "/var/lib/xkb", "--bind", app, "/opt/mp", "--bind", evidence, "/evidence", "--chdir", "/opt/mp"]
        env = {"HOME": "/home/test", "USER": "test", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin",
               "XDG_CONFIG_HOME": "/home/test/.config", "XDG_DATA_HOME": "/home/test/.local/share",
               "DISPLAY": ":58", "SKIP_STARTUP_PLUGINS": "2", "LIBGL_ALWAYS_SOFTWARE": "1"}
        for key, value in env.items():
            cmd.extend(["--setenv", key, value])
        subprocess.run(cmd + ["/bin/bash", "/evidence/capture.sh"], check=True, timeout=300)
        for name in ["methods.txt", "interfaces.txt", "windows-flight-data.txt", "initial-user-config.xml"]:
            shutil.copyfile(evidence / name, out / (case + "-" + name))
        subprocess.run(["convert", evidence / "screen-flight-data.xwd", out / (case + ".png")], check=True)
        subprocess.run(["convert", evidence / "screen-zoomed.xwd", out / (case + "-zoomed.png")], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--case", choices=["empty", "synthetic"], action="append")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for fixture in args.case or ["empty", "synthetic"]:
        capture(fixture, args.out)
