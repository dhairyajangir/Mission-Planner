"""Run the disconnected DATA Scripts observation in the private Ubuntu-E fixture."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "gui-original-mono-evidence-20261122"
WORK = Path("/tmp/mission-planner-original-gui-nov21")


def run(destination, case):
    destination.mkdir(exist_ok=False, parents=True)
    archive = ROOT / "mission-planner-portable.zip"
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory(dir=WORK) as scratch:
        stage = Path(scratch)
        app = stage / "app"
        evidence = stage / "results"
        evidence.mkdir()
        subprocess.run(["unzip", "-qo", archive, "-d", app], check=True)
        base = (BASE / "disconnected/capture.sh").read_text().split("# An operator reads")[0]
        old = "<DisabledPlugins>%s</DisabledPlugins>"
        assert base.count(old) == 1
        base = base.replace(old, old + "<tabcontrolactions>tabScripts</tabcontrolactions>")
        base = base.replace('Xvfb "$DISPLAY" -screen', 'mkdir -p /tmp/fb\nXvfb "$DISPLAY" -fbdir /tmp/fb -screen')
        base = base.replace('xwd -silent -root -out', 'cp /tmp/fb/Xvfb_screen0')
        base = base.replace("i<100;i++", "i<220;i++").replace("mono MissionPlanner.exe", "mono --interp MissionPlanner.exe")
        actions = (HERE / "actions.sh").read_text()
        if case == "control":
            import hashlib
            control = HERE / "display-control.py"
            fixture = evidence / control.name
            shutil.copyfile(control, fixture)
            digest = hashlib.sha256(control.read_bytes()).hexdigest()
            actions = actions.replace("/opt/mp/Scripts/datetime.py", "/evidence/display-control.py")
            actions = actions.replace("d6654fcdf1521802d75cd596df2c7285d22e427d2e1356dc265d416e3006221c", digest)
            actions = actions.replace(".*datetime.py$", ".*display-control.py$").replace("stock datetime.py", "display-control.py")
        elif case == "diagnostic":
            trace = "M:MissionPlanner.Script:runScript,M:MissionPlanner.MsgBox.CustomMessageBox:Show,M:CustomMessageBox:Show"
            base = base.replace("mono --interp MissionPlanner.exe", "mono --interp --trace=" + trace + " MissionPlanner.exe")
        (evidence / "capture.sh").write_text(base + actions)
        root = WORK / "root"
        result = subprocess.run([root / "usr/bin/bwrap", "--die-with-parent", "--unshare-all", "--new-session",
            "--cap-drop", "ALL", "--clearenv", "--ro-bind", root, "/", "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--tmpfs", "/home/test", "--tmpfs", "/var/lib/xkb", "--bind", app, "/opt/mp",
            "--bind", evidence, "/evidence", "--chdir", "/opt/mp", "--setenv", "HOME", "/home/test",
            "--setenv", "USER", "test", "--setenv", "LANG", "C.UTF-8", "--setenv", "PATH", "/usr/bin:/bin",
            "--setenv", "XDG_CONFIG_HOME", "/home/test/.config", "--setenv", "XDG_DATA_HOME", "/home/test/.local/share",
            "--setenv", "DISPLAY", ":48", "--setenv", "LIBGL_ALWAYS_SOFTWARE", "1", "--setenv", "SKIP_STARTUP_PLUGINS",
            "2", "/bin/bash", "/evidence/capture.sh"])
        for path in evidence.iterdir():
            if path.suffix == ".xwd" and path.stat().st_size:
                subprocess.run(["convert", path, destination / (path.stem + ".png")], check=True)
            elif path.suffix in {".sh", ".txt", ".xml", ".log"}:
                shutil.copyfile(path, destination / path.name)
        subprocess.run([sys.executable, BASE / "runtime/compare_archive.py", archive, app,
                        destination / "archive-comparison.json"], check=True)
        result.check_returncode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--case", choices=("stock", "control", "diagnostic"), default="stock")
    args = parser.parse_args()
    run(args.destination, args.case)
