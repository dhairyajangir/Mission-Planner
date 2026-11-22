"""Open the original disconnected HUD context menu with and without the stock HUD Items plugin."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GUEST = Path("/tmp/mission-planner-original-gui-nov21/root")
PLUGIN = "plugins/example9-hudonoff.cs"
SHA = "f1cfaa0c2ce26cd03522c142a52eb648e32185f9d25144016ba4178e293e6b4f"
COMPARE = ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py"


def run(case, dest):
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="hud-plugin-", dir=GUEST.parent) as tmp:
        app, evidence = Path(tmp) / "app", Path(tmp) / "evidence"
        app.mkdir()
        evidence.mkdir()
        archive = ROOT / "mission-planner-portable.zip"
        with ZipFile(archive) as release:
            assert hashlib.sha256(release.read(PLUGIN)).hexdigest() == SHA
            release.extractall(app)
        subprocess.run([sys.executable, COMPARE, archive, app, dest / "archive-before.json"], check=True)
        start = (ROOT / "gui-original-offline-grid-settings/capture.sh").read_text().split("sleep 6\nsnapshot startup")[0]
        if case == "enabled":
            before = " | sort | paste -sd ';')"
            assert start.count(before) == 1
            start = start.replace(before, " | grep -vxF 'example9-hudonoff.cs' | sort | paste -sd ';')")
        start += """
sleep 8
snapshot startup
xdotool mousemove 235 237 click 3
sleep 4
snapshot hud-menu
xdotool mousemove 410 425
sleep 4
snapshot hud-items
sleep 4
snapshot hud-settled
cat /proc/net/dev > /evidence/interfaces.txt
"""
        (evidence / "capture.sh").write_text(start)
        os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
        cmd = [GUEST / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--cap-drop", "ALL", "--clearenv",
               "--ro-bind", GUEST, "/", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home/test",
               "--tmpfs", "/var/lib/xkb", "--bind", app, "/opt/mp", "--bind", evidence, "/evidence", "--chdir", "/opt/mp"]
        for key, value in {"DISPLAY":":58", "HOME":"/home/test", "USER":"test", "LANG":"C.UTF-8", "PATH":"/usr/bin:/bin",
                "XDG_CONFIG_HOME":"/home/test/.config", "XDG_DATA_HOME":"/home/test/.local/share",
                "SKIP_STARTUP_PLUGINS":"2", "LIBGL_ALWAYS_SOFTWARE":"1"}.items():
            cmd.extend(["--setenv", key, value])
        subprocess.run(cmd + ["/bin/bash", "/evidence/capture.sh"], check=True, timeout=335)
        for f in evidence.glob("screen-*.xwd"):
            subprocess.run(["convert", f, dest / (f.stem[7:] + ".png")], check=True)
        for f in evidence.iterdir():
            if f.name in ("initial-user-config.xml", "interfaces.txt", "observation.log") or f.name.startswith("windows-"):
                shutil.copyfile(f, dest / f.name)
        with (evidence / "release.log").open("rb") as src, gzip.open(dest / "release.log.gz", "wb") as out:
            shutil.copyfileobj(src, out)
        subprocess.run([sys.executable, COMPARE, archive, app, dest / "archive-after.json"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=("enabled", "disabled"), action="append")
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    for case in args.case or ("enabled", "disabled"):
        run(case, args.out / case)
