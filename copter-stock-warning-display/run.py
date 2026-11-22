"""Capture one disconnected stock DATA screen with a private local warning rule."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "gui-original-mono-evidence-20261122"
GUEST = Path("/tmp/mission-planner-original-gui-nov21/root")


def run(case):
    if case not in ("equal", "greater"):
        raise ValueError(case)
    dest = HERE / case
    dest.mkdir(exist_ok=False)
    tmp = Path(tempfile.mkdtemp(prefix="stock-warning-" + case + "-"))
    print(tmp, flush=True)
    app, obs = tmp / "app", tmp / "obs"
    obs.mkdir()
    archive = ROOT / "mission-planner-portable.zip"
    subprocess.run(["unzip", "-q", archive, "-d", app], check=True)
    tree = ET.parse(ROOT / "gui-original-offline-warning-rule/focused/warnings-saved.xml")
    rule = tree.getroot().find("CustomWarning")
    rule.find("Name").text = "alt"
    rule.find("type").text = "Coloring"
    rule.find("RepeatTime").text = "0"
    rule.find("ConditionType").text = {"equal": "EQ", "greater": "GT"}[case]
    rule.find("Text").text = "Altitude display comparison"
    ET.SubElement(rule, "color").text = "Gold"
    tree.write(obs / "warnings.xml", encoding="utf-8", xml_declaration=True)
    shutil.copyfile(ROOT / "gui-original-offline-warning-rule/focused/initial-user-config.xml",
                    obs / "config.xml")
    shutil.copyfile(HERE / "guest.sh", obs / "guest.sh")
    cpus = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpus[-1 if case == "equal" else 0]})
    guest = [GUEST/"usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
             "--cap-drop", "ALL", "--clearenv", "--ro-bind", GUEST, "/", "--proc", "/proc", "--dev", "/dev",
             "--tmpfs", "/tmp", "--tmpfs", "/home/test", "--tmpfs", "/var/lib/xkb",
             "--bind", app, "/opt/mp", "--bind", obs, "/evidence", "--chdir", "/opt/mp",
             "--setenv", "HOME", "/home/test", "--setenv", "USER", "test", "--setenv", "LANG", "C.UTF-8",
             "--setenv", "XDG_DATA_HOME", "/home/test/.local/share", "--setenv", "XDG_CONFIG_HOME", "/home/test/.config",
             "--setenv", "DISPLAY", ":64", "--setenv", "LIBGL_ALWAYS_SOFTWARE", "1", "--setenv", "PATH", "/usr/bin:/bin",
             "/bin/bash", "/evidence/guest.sh"]
    completed = subprocess.run(guest)
    for name in ("warnings.xml", "observation.log", "windows.txt"):
        if (obs / name).exists():
            shutil.copyfile(obs / name, dest / name)
    for frame in obs.glob("*.xwd"):
        subprocess.run(["convert", frame, "-strip", dest / (frame.stem + ".png")], check=True)
    log = (obs / "release.log").read_text(errors="replace").splitlines()
    markers = ("appload time", "Data Dir ", "FW Desc ", "Failed to read Warning", "log4net:ERROR")
    (dest / "release-excerpt.log").write_text("\n".join(t for t in log if any(m in t for m in markers)) + "\n")
    subprocess.run([sys.executable, BASE / "runtime/compare_archive.py", archive, app,
                    dest / "archive-comparison.json"], check=True)
    completed.check_returncode()


if __name__ == "__main__":
    run(sys.argv[1])
