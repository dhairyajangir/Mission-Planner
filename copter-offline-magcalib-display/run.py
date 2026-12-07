"""Run under Ubuntu-E with no vehicle, serial device or external network."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
BASE = REPO / "gui-original-mono-evidence-20261122"
WORK = Path("/tmp/mission-planner-original-gui-nov21")
FIXTURE = REPO / "sitl-evidence/tlog-playback-probe/control.tlog"


def run():
    guestroot = WORK / "root"
    with tempfile.TemporaryDirectory(dir=WORK, prefix="app-maglog-") as app_name, tempfile.TemporaryDirectory(dir=WORK, prefix="obs-maglog-") as out_name:
        app, out = Path(app_name), Path(out_name)
        print("Recording", out, flush=True)
        subprocess.run(["unzip", "-qo", REPO / "mission-planner-portable.zip", "-d", app], check=True)
        shutil.copyfile(FIXTURE, out / "control.tlog")
        startup = (BASE / "disconnected/capture.sh").read_text().split("# An operator reads")[0]
        startup = startup.replace('Xvfb "$DISPLAY" -screen', 'mkdir -p /tmp/fb\nXvfb "$DISPLAY" -fbdir /tmp/fb -screen')
        startup = startup.replace('xwd -silent -root -out "/evidence/screen-$1.xwd"', 'cp /tmp/fb/Xvfb_screen0 "/evidence/screen-$1.xwd"')
        startup = startup.replace('xwininfo -root -tree > "/evidence/windows-$1.txt"',
                                  'for attempt in {1..6}; do xwininfo -root -tree > "/evidence/windows-$1.txt" && break; sleep 1; done')
        startup = startup.replace("i<100;i++", "i<220;i++").replace("mono MissionPlanner.exe", "mono --interp MissionPlanner.exe")
        (out / "capture.sh").write_text(startup + (HERE / "actions.sh").read_text())
        os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
        proc = subprocess.run([guestroot / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
                               "--cap-drop", "ALL", "--clearenv", "--ro-bind", guestroot, "/", "--proc", "/proc",
                               "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home/test", "--tmpfs", "/var/lib/xkb",
                               "--bind", app, "/opt/mp", "--bind", out, "/evidence", "--chdir", "/opt/mp",
                               "--setenv", "HOME", "/home/test", "--setenv", "USER", "test", "--setenv", "LANG", "C.UTF-8",
                               "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "XDG_CONFIG_HOME", "/home/test/.config",
                               "--setenv", "XDG_DATA_HOME", "/home/test/.local/share", "--setenv", "DISPLAY", ":48",
                               "--setenv", "SKIP_STARTUP_PLUGINS", "2", "--setenv", "LIBGL_ALWAYS_SOFTWARE", "1",
                               "/bin/bash", "/evidence/capture.sh"])
        for pattern in ("capture.sh", "initial-user-config.xml", "release.log", "observation.log", "windows-*.txt", "tool.txt"):
            for file in out.glob(pattern):
                shutil.copyfile(file, HERE / file.name)
        for file in out.glob("*.xwd"):
            if file.stat().st_size and (proc.returncode or file.stem != "screen-startup"):
                subprocess.run(["convert", file, HERE / (file.stem + ".png")], check=True)
        subprocess.run([sys.executable, BASE / "runtime/compare_archive.py", REPO / "mission-planner-portable.zip",
                        app, HERE / "archive-comparison.json"], check=True)
        proc.check_returncode()


if __name__ == "__main__":
    run()
