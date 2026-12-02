"""Run the stock Mission Planner 1.3.83 release against the scripted MAVLink peer (Ubuntu-E guest).

Same method as gui-original-copter-osd/run.py and gui-original-copter-sensor-options/capture.sh:
fresh extraction of mission-planner-portable.zip, `mono --interp MissionPlanner.exe`, Xvfb, xdotool,
bubblewrap with every namespace unshared (private loopback). The only change is that the simulator
launch is replaced by vehicle.py (a scripted peer), bound read-only into the guest together with the
host's python3.12 and the repo's pymavlink copy.

Usage (in Ubuntu-E): python3 -B run.py <profile ateryx|copter34> <params.json> <destination>
Then drive the session by writing /evidence/action-N files (see actions.sh) via drive.py.
"""
import gzip
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path('/mnt/e/DroneProject/The Drone Project/mission-planner-rea-upload')
WORK = Path("/tmp/mission-planner-original-gui-nov21")   # prepared guest root (shared, read-only use)
MINE = Path("/tmp/mp-codex-compass")                  # this worker's private scratch
ARCHIVE = REPO.parent / "mission-planner-portable.zip"
PORT = 15960
DISPLAY = ":57"


def launch(profile, params, destination):
    destination.mkdir(parents=True, exist_ok=False)
    MINE.mkdir(exist_ok=True)
    app = Path(tempfile.mkdtemp(prefix="app-", dir=MINE))
    out = Path(tempfile.mkdtemp(prefix="out-", dir=MINE))
    home = Path(tempfile.mkdtemp(prefix="home-", dir=MINE))
    sim = Path(tempfile.mkdtemp(prefix="sim-", dir=MINE))
    print(out, flush=True)
    (out / "extracted-path.txt").write_text(str(app))
    shutil.copyfile(REPO / "gui-original-scripted-ConfigAteryx/vehicle.py", sim / "vehicle.py")
    shutil.copyfile(HERE / "peer.py", sim / "peer.py")
    shutil.copyfile(HERE / "reports.json", sim / "reports.json")
    libraries = Path(tempfile.mkdtemp(prefix="libs-", dir=MINE))
    (libraries / "libdl.so").symlink_to("/usr/lib/x86_64-linux-gnu/libdl.so.2")
    shutil.copyfile(params, sim / "params.json")
    shutil.copytree(REPO / "sitl-evidence/python/pymavlink", sim / "py/pymavlink")
    subprocess.run(["unzip", "-qo", ARCHIVE, "-d", app], check=True)
    startup = (REPO / "gui-original-copter-sensor-options/capture.sh").read_text().split("# An operator reads")[0]
    old_sim = ("    sha256sum /sim/arducopter\n"
               "    (cd /sim && exec ./arducopter --model +) > /evidence/copter.log 2>&1 &\n")
    assert old_sim in startup and "mono --interp MissionPlanner.exe" in startup and '"Port":5760' in startup
    new_sim = (HERE / "peer-start.sh").read_text()
    startup = startup.replace(old_sim, new_sim).replace('"Port":5760', f'"Port":{PORT}')
    startup = startup.replace('"Label":"Mavlink sitl port"', '"Label":"Scripted peer port"')
    (out / "capture.sh").write_text(startup + (HERE / "actions.sh").read_text())
    root = WORK / "root"
    guest = [root / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--cap-drop", "ALL",
             "--clearenv", "--ro-bind", root, "/", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
             "--ro-bind", "/usr/bin/python3.12", "/tmp/pyhost/bin/python3.12",
             "--ro-bind", "/usr/lib/python3.12", "/tmp/pyhost/lib/python3.12",
             "--ro-bind", libraries, "/tmp/playback-libs",
             "--setenv", "LD_LIBRARY_PATH", "/tmp/playback-libs",
             "--bind", home, "/home/test", "--tmpfs", "/var/lib/xkb", "--ro-bind", sim, "/sim",
             "--bind", app, "/opt/mp", "--bind", out, "/evidence", "--chdir", "/opt/mp",
             "--setenv", "HOME", "/home/test", "--setenv", "USER", "test", "--setenv", "LANG", "C.UTF-8",
             "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "PYTHONHOME", "/tmp/pyhost",
             "--setenv", "PYMAVLINK_PATH", "/sim/py",
             "--setenv", "XDG_CONFIG_HOME", "/home/test/.config", "--setenv", "XDG_DATA_HOME", "/home/test/.local/share",
             "--setenv", "DISPLAY", DISPLAY, "--setenv", "SKIP_STARTUP_PLUGINS", "2", "--setenv", "USE_COPTER", "1",
             "--setenv", "LIBGL_ALWAYS_SOFTWARE", "1", "/bin/bash", "/evidence/capture.sh"]
    proc = subprocess.run(guest)
    for src in sorted(out.glob("screen-*.xwd")):
        if src.stat().st_size == 0:
            continue
        label = src.stem.removeprefix("screen-")
        subprocess.run(["convert", src, destination / (label + ".png")], check=True)
        shutil.copyfile(out / ("windows-" + label + ".txt"), destination / ("windows-" + label + ".txt"))
    for name in ("capture.sh", "observation.log", "release.log", "vehicle.log", "vehicle-events.jsonl",
                 "initial-user-config.xml"):
        if (out / name).is_file():
            shutil.copyfile(out / name, destination / name)
    logs = sorted(home.rglob("*.tlog"))
    if logs:
        with logs[-1].open("rb") as f, gzip.open(destination / "gui.tlog.gz", "wb") as g:
            shutil.copyfileobj(f, g)
    subprocess.run([sys.executable, REPO / "gui-original-mono-evidence-20261122/runtime/compare_archive.py",
                    ARCHIVE, app, destination / "archive-comparison.json"], check=True)
    proc.check_returncode()


if __name__ == "__main__":
    launch(sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
