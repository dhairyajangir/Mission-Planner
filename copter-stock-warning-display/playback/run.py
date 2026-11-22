"""Play an existing read-only Copter TLOG in a fresh disconnected stock GUI."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INPUT = ROOT / "sitl-evidence/copter-fault-batch-b/mf-X/mavlink.tlog"
GUEST = Path("/tmp/mission-planner-original-gui-nov21/root")


def run(panel=False):
    tmp = Path(tempfile.mkdtemp(prefix="stock-warning-playback-"))
    print(tmp, flush=True)
    app, obs = tmp / "app", tmp / "obs"
    obs.mkdir()
    archive = ROOT / "mission-planner-portable.zip"
    subprocess.run(["unzip", "-q", archive, "-d", app], check=True)
    tree = ET.parse(HERE.parent / "greater/warnings.xml")
    tree.find(".//Warning").text = "10"
    tree.write(obs / "warnings.xml", encoding="utf-8", xml_declaration=True)
    shutil.copyfile(ROOT / "gui-original-offline-warning-rule/focused/initial-user-config.xml", obs / "config.xml")
    script = (HERE / "guest.sh").read_text()
    if panel:
        script = script.split("xdotool windowfocus")[0] + (HERE / "panel.sh").read_text()
    (obs / "guest.sh").write_text(script)
    (obs / "archive.tlog").touch()
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    cmd = [GUEST/"usr/bin/bwrap","--die-with-parent","--new-session","--unshare-all","--cap-drop","ALL",
           "--clearenv","--ro-bind",GUEST,"/","--proc","/proc","--dev","/dev","--tmpfs","/tmp","--tmpfs","/home/test",
           "--tmpfs","/var/lib/xkb","--bind",app,"/opt/mp","--bind",obs,"/evidence","--ro-bind",INPUT,"/evidence/archive.tlog",
           "--chdir","/opt/mp","--setenv","HOME","/home/test","--setenv","USER","test","--setenv","LANG","C.UTF-8",
           "--setenv","XDG_DATA_HOME","/home/test/.local/share","--setenv","XDG_CONFIG_HOME","/home/test/.config",
           "--setenv","LIBGL_ALWAYS_SOFTWARE","1","--setenv","PATH","/usr/bin:/bin","--setenv","DISPLAY",":66",
           "/bin/bash","/evidence/guest.sh"]
    result = subprocess.run(cmd)
    subprocess.run([sys.executable, ROOT/"gui-original-mono-evidence-20261122/runtime/compare_archive.py",
                    archive, app, obs/"archive-comparison.json"], check=True)
    result.check_returncode()


if __name__ == "__main__":
    run("--panel" in sys.argv[1:])
