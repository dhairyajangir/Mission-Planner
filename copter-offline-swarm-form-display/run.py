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



def run(raised=False, ready=False, profile=False, plain=False):
    dest = HERE / "plain-raised" if plain else (HERE / "verified-profile" if profile else (HERE / "form" if ready else (HERE / "raised" if raised else HERE)))
    dest.mkdir(exist_ok=True)
    guestroot = WORK / "root"
    with tempfile.TemporaryDirectory(dir=WORK, prefix="app-empty-formation-") as app_name, tempfile.TemporaryDirectory(dir=WORK, prefix="obs-empty-formation-") as out_name:
        app, out = Path(app_name), Path(out_name)
        print("Recording", out, flush=True)
        subprocess.run(["unzip", "-qo", REPO / "mission-planner-portable.zip", "-d", app], check=True)
        shutil.copyfile(HERE / "CloseWindow.cs", out / "CloseWindow.cs")
        startup = (BASE / "disconnected/capture.sh").read_text().split("# An operator reads")[0]
        startup = startup.replace('Xvfb "$DISPLAY" -screen', 'mkdir -p /tmp/fb\nXvfb "$DISPLAY" -fbdir /tmp/fb -screen')
        startup = startup.replace('xwd -silent -root -out "/evidence/screen-$1.xwd"', 'cp /tmp/fb/Xvfb_screen0 "/evidence/screen-$1.xwd"')
        startup = startup.replace('xwininfo -root -tree > "/evidence/windows-$1.txt"',
                                  'for attempt in {1..6}; do xwininfo -root -tree > "/evidence/windows-$1.txt" && break; sleep 1; done')
        startup = startup.replace("i<100;i++", "i<220;i++").replace("mono MissionPlanner.exe", "mono --interp MissionPlanner.exe")
        startup = startup.replace("</DisabledPlugins></Config>","</DisabledPlugins><AutoConnect>[]</AutoConnect></Config>")
        if ready or plain:
            startup=startup.replace("i<30;i++", "i<180;i++")
        if ready:
            startup=startup.replace("mono --interp MissionPlanner.exe", "mono --interp --trace=M:MissionPlanner.temp:BUT_swarm_Click,T:MissionPlanner.Swarm.FormationControl MissionPlanner.exe")
        if profile:
            # A retained original window reached appload offline before any manual TCP connection.
            reference = REPO/"gui-original-copter-adsb-expose-comparison/comparison/initial-user-config.xml"
            shutil.copyfile(reference,out/"reference-profile.xml")
            block = startup.split('elif [[ "${SKIP_STARTUP_PLUGINS:-0}" == 2 ]]; then',1)[1]
            original = block.split("\nfi\n",1)[0]
            startup=startup.replace(original,'\n    mkdir -p "$XDG_DATA_HOME/Mission Planner"\n    cp /evidence/reference-profile.xml "$XDG_DATA_HOME/Mission Planner/config.xml"\n    cp /evidence/reference-profile.xml /evidence/initial-user-config.xml')
        (out / "capture.sh").write_text(startup + (HERE / ("actions-raised.sh" if raised else "actions.sh")).read_text())
        if not ready:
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
        for pattern in ("capture.sh", "initial-user-config.xml", "release.log", "observation.log","xvfb.log", "windows-*.txt","sockets-*.txt","form*.txt","entry.txt","pointer-entry.txt","telemetry-files.txt"):
            for file in out.glob(pattern):
                shutil.copyfile(file, dest / file.name)
        for file in out.glob("*.xwd"):
            if file.stat().st_size and (proc.returncode or file.stem != "screen-startup"):
                subprocess.run(["convert", file, dest / (file.stem + ".png")], check=True)
        subprocess.run([sys.executable, BASE / "runtime/compare_archive.py", REPO / "mission-planner-portable.zip",
                        app, dest / "archive-comparison.json"], check=True)
        (dest/"exit-code.txt").write_text(str(proc.returncode)+"\n")
        proc.check_returncode()


if __name__ == "__main__":
    run(any(a in sys.argv[1:] for a in ("--raised","--ready","--profile","--plain")), any(a in sys.argv[1:] for a in ("--ready","--profile")), "--profile" in sys.argv[1:], "--plain" in sys.argv[1:])
