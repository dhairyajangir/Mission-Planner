"""Run the stock layout selector in a private Xvfb session with optional disarmed loopback."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = Path("/tmp/mission-planner-original-gui-nov21")
GUEST = WORK / "root"
BASE = ROOT / "gui-original-copter-friendly-params"
COMPARE = ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py"
SIM = Path("/home/think/ap-snapshot/build/sitl/bin/arducopter")


def archive_check(app, output):
    subprocess.run([sys.executable, COMPARE, ROOT / "mission-planner-portable.zip", app, output], check=True)


def run(connected, dest):
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="friendly-pages-", dir=WORK) as tmp:
        app, log = (Path(tmp) / name for name in ("app", "log"))
        app.mkdir()
        log.mkdir()
        with ZipFile(ROOT / "mission-planner-portable.zip") as release:
            release.extractall(app)
        archive_check(app, dest / "archive-before.json")
        assert not (app / "custom.displayview").exists()
        shutil.copyfile(HERE / "custom.displayview", log / "custom.displayview")
        if connected:
            assert hashlib.sha256(SIM.read_bytes()).hexdigest() == "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54"
        start = (BASE / "capture.sh").read_text().split("sleep 6\nsnapshot startup")[0]
        start = start.replace('Xvfb "$DISPLAY" -screen', 'mkdir -p /tmp/fb\nXvfb "$DISPLAY" -fbdir /tmp/fb -screen')
        start = start.replace("i<100;i++", "i<180;i++")
        run_trace = ",".join([
            "M:MissionPlanner.GCSViews.ConfigurationView.ConfigPlanner:CMB_Layout_SelectedIndexChanged",
            "M:MissionPlanner.Utilities.DisplayViewExtensions:Custom",
            "M:MissionPlanner.GCSViews.ConfigurationView.ConfigFriendlyParams:Activate",
            "M:MissionPlanner.GCSViews.ConfigurationView.ConfigFriendlyParamsAdv:Activate"])
        start = start.replace("mono --interp MissionPlanner.exe", f"mono --interp --trace={run_trace} MissionPlanner.exe")
        # actions.sh is safe to exit early if an expected page is absent.
        actions = (HERE / "actions.sh").read_text()
        body = "(\n" + actions + "\n)\n"
        tail = """
cat /proc/net/dev > /evidence/interfaces.txt
mkdir -p /evidence/telemetry
find "$HOME" -name '*.tlog' -type f -exec cp {} /evidence/telemetry/ \\;
cp "$XDG_DATA_HOME/Mission Planner/config.xml" /evidence/profile-after.xml
"""
        (log / "capture.sh").write_text(start + body + tail)
        os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
        cmd = [GUEST / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--cap-drop", "ALL", "--clearenv",
               "--ro-bind", GUEST, "/", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home/test", "--tmpfs", "/var/lib/xkb"]
        if connected:
            cmd.extend(["--tmpfs", "/sim", "--ro-bind", SIM, "/sim/arducopter"])
        cmd.extend(["--bind", app, "/opt/mp", "--bind", log, "/evidence", "--chdir", "/opt/mp"])
        for key, value in {"DISPLAY":":29", "HOME":"/home/test", "USER":"test", "LANG":"C.UTF-8",
                "PATH":"/usr/bin:/bin", "XDG_CONFIG_HOME":"/home/test/.config","XDG_DATA_HOME":"/home/test/.local/share",
                "USE_COPTER":str(int(connected)), "SKIP_STARTUP_PLUGINS":"2","LIBGL_ALWAYS_SOFTWARE":"1"}.items():
            cmd.extend(["--setenv", key, value])
        proc = subprocess.Popen(cmd + ["/bin/bash", "/evidence/capture.sh"])
        began = time.monotonic()
        # The connected Mono layout can take time to paint. Gate the UI action on
        # the label and selected value already seen in the disconnected original.
        reference = HERE / "offline/planner.png"
        reference_rect = "220x16+263+599"
        def rgb(path, region=reference_rect):
            return subprocess.check_output(["convert", path, "-crop", region, "+repage", "-depth", "8", "RGB:-"])
        expected = rgb(reference) if connected else b""
        choices_rect = "50x12+366+650"
        expected_choices = rgb(HERE / "offline/choices.png", choices_rect) if connected else b""
        while proc.poll() is None:
            if time.monotonic() - began > 850:
                proc.terminate()
                proc.wait()
                raise TimeoutError("Private observation exceeded time limit")
            snapshot = log / "probe.xwd"
            if connected and snapshot.is_file() and not (log / "layout-ready").exists():
                if rgb(snapshot) == expected:
                    (log / "layout-ready").touch()
            dropdown = log / "dropdown.xwd"
            if connected and dropdown.is_file() and not (log / "options-ready").exists():
                if rgb(dropdown, choices_rect) == expected_choices:
                    (log / "options-ready").touch()
            time.sleep(1)
        for f in log.glob("*.xwd"):
            if f.stem in ("probe", "dropdown"):
                continue
            subprocess.run(["convert", f, dest / (f.stem + ".png")], check=True)
        for f in log.glob("*"):
            if f.is_file() and f.suffix in (".txt", ".xml", ".log") and f.name not in ("release.log","display.txt","xvfb.log"):
                shutil.copyfile(f, dest / f.name)
        with (log / "release.log").open("rb") as source, gzip.open(dest / "release.log.gz", "wb") as target:
            shutil.copyfileobj(source, target)
        for tlog in (log / "telemetry").glob("*.tlog"):
            with tlog.open("rb") as src, gzip.open(dest / "vehicle.tlog.gz", "wb") as target:
                shutil.copyfileobj(src, target)
        archive_check(app, dest / "archive-after.json")
        if proc.returncode:
            raise SystemExit(proc.returncode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=["offline", "connected"])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    run(args.case == "connected", args.out or HERE / args.case)
