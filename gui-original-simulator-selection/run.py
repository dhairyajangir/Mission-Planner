"""Observe the original Simulation selector under Ubuntu-E; no vehicle control is used."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "gui-original-mono-evidence-20261122"
ARCHIVE = HERE.parent.parent / "mission-planner-portable.zip"
WORK = Path("/tmp/mission-planner-original-gui-nov21")

def run():
    out = Path(tempfile.mkdtemp(prefix="simselector-", dir=WORK / "results"))
    app = Path(tempfile.mkdtemp(prefix="app-simselector-", dir=WORK))
    print(out.name, flush=True)
    subprocess.run(["unzip", "-qo", ARCHIVE, "-d", app], check=True)
    startup = (BASE / "disconnected/capture.sh").read_text().split("# An operator reads")[0]
    # Read the private Xvfb framebuffer directly; xwd's X_GetImage failed on this screen.
    startup = startup.replace('Xvfb "$DISPLAY" -screen',
                              'mkdir -p /tmp/framebuffer\nXvfb "$DISPLAY" -fbdir /tmp/framebuffer -screen')
    startup = startup.replace('xwd -silent -root -out', 'cp /tmp/framebuffer/Xvfb_screen0')
    startup = startup.replace('<Config><DisabledPlugins>', '<Config><AutoConnect>[]</AutoConnect><DisabledPlugins>')
    startup = startup.replace('Preloaded only DisabledPlugins', 'Preloaded empty AutoConnect and DisabledPlugins')
    startup = startup.replace('i<100;i++', 'i<220;i++')
    (out / "capture.sh").write_text(startup + (HERE / "actions.sh").read_text())
    root = WORK / "root"
    result = subprocess.run([root / "usr/bin/bwrap", "--die-with-parent", "--new-session",
        "--unshare-all", "--cap-drop", "ALL", "--clearenv", "--ro-bind", root, "/", "--proc", "/proc",
        "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home/test", "--tmpfs", "/var/lib/xkb",
        "--bind", app, "/opt/mp", "--bind", out, "/evidence", "--chdir", "/opt/mp",
        "--setenv", "HOME", "/home/test", "--setenv", "USER", "test", "--setenv", "LANG", "C.UTF-8",
        "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "XDG_CONFIG_HOME", "/home/test/.config",
        "--setenv", "XDG_DATA_HOME", "/home/test/.local/share", "--setenv", "DISPLAY", ":59",
        "--setenv", "SKIP_STARTUP_PLUGINS", "2", "--setenv", "LIBGL_ALWAYS_SOFTWARE", "1",
        "/bin/bash", "/evidence/capture.sh"])
    subprocess.run([sys.executable, BASE / "runtime/compare_archive.py", ARCHIVE, app, HERE / "archive-comparison.json"], check=True)
    for name in ("observation.log", "initial-user-config.xml", "before-cache.txt", "after-cache.txt",
                 "before-processes.txt", "after-processes.txt"):
        if (out / name).exists():
            shutil.copyfile(out / name, HERE / name)
    for label in ("startup", "simulation", "settled"):
        frame = out / f"screen-{label}.xwd"
        if frame.exists():
            subprocess.run(["convert", frame, HERE / (label + ".png")], check=True)
    tree = out / "windows-settled.txt"
    if tree.exists():
        lines = tree.read_text().splitlines()
        filtered = [l.strip() for l in lines if re.search(
                r'"(?:.*[Ss]im.*|.*[Ss]warm.*|Plane|Rover|Multirotor|Helicopter|.*firmware to run|Home Location.*|Heading|Options|Advanced users only|Wipe|Extra command line|Model|Latest \(Dev\)|Skip Download|Stable|Beta|[0-9]+)"', l)]
        (HERE / "controls.txt").write_text("\n".join(filtered) + "\n")
    raw = (out / "release.log").read_text(errors="replace").splitlines()
    (HERE / "release-excerpt.log").write_text("\n".join(l for l in raw if any(k in l.lower() for k in
        ("appload time", "missionplanner.gcsviews.sitl", "open simulation", "/sitl/", "startsil", "startsitl"))) + "\n")
    result.check_returncode()

if __name__ == "__main__":
    run()
