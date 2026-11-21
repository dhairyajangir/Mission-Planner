"""Open two optional-hardware pages in a new bubblewrap/Mono guest using local Copter SITL."""
from pathlib import Path
import gzip
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = Path("/tmp/mission-planner-original-gui-nov21")
SIM = Path("/home/think/ap-snapshot/build/sitl/bin/arducopter")

def run(destination, interpreter=False):
    destination.mkdir(parents=True, exist_ok=False)
    archive = ROOT/"mission-planner-portable.zip"
    app = Path(tempfile.mkdtemp(prefix="app-airflow-", dir=WORK))
    out = Path(tempfile.mkdtemp(prefix="airflow-", dir=WORK/"results"))
    profile = Path(tempfile.mkdtemp(prefix="home-airflow-", dir=WORK))
    print(out, flush=True)
    if hashlib.sha256(SIM.read_bytes()).hexdigest() != "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54":
        raise ValueError("Unexpected simulator")
    subprocess.run(["unzip","-qo",archive,"-d",app],check=True)
    common = (ROOT/"gui-original-copter-sensor-options/capture.sh").read_text().split("# An operator reads")[0]
    common = "\n".join(line for line in common.splitlines() if "printf '<AutoConnect>" not in line) + "\n"
    if not interpreter:
        common = common.replace("mono --interp MissionPlanner.exe","mono MissionPlanner.exe")
    common = common.replace("printf '</Config>","printf '<AutoConnect>[]</AutoConnect><comport>TCP</comport></Config>")
    nav = (ROOT/"gui-original-copter-osd/actions.sh").read_text().split("act 143 643 hardware-osd")[0]
    assert nav.rstrip().endswith("snapshot optional")
    nav = nav.replace("act 160 224 optional", """sleep 8
snapshot setup-ready
for attempt in 1 2 3; do
    act 160 224 optional-$attempt
    sleep 5
    if grep -Fq 'Open MissionPlanner.GCSViews.ConfigurationView.ConfigOptional' /evidence/release.log; then break; fi
done""")
    (out/"capture.sh").write_text(common + "MANUAL=1\n" + nav + (HERE/"actions.sh").read_text())
    guest = [WORK/"root/usr/bin/bwrap","--die-with-parent","--new-session","--unshare-all","--cap-drop","ALL",
        "--clearenv","--ro-bind",WORK/"root","/","--proc","/proc","--dev","/dev","--tmpfs","/tmp",
        "--bind",profile,"/home/test","--tmpfs","/var/lib/xkb","--tmpfs","/sim","--ro-bind",SIM,"/sim/arducopter",
        "--bind",app,"/opt/mp","--bind",out,"/evidence","--chdir","/opt/mp","--setenv","HOME","/home/test",
        "--setenv","USER","test","--setenv","LANG","C.UTF-8","--setenv","PATH","/usr/bin:/bin",
        "--setenv","XDG_CONFIG_HOME","/home/test/.config","--setenv","XDG_DATA_HOME","/home/test/.local/share",
        "--setenv","DISPLAY",":46","--setenv","SKIP_STARTUP_PLUGINS","2","--setenv","USE_COPTER","1",
        "--setenv","LIBGL_ALWAYS_SOFTWARE","1","/bin/bash","/evidence/capture.sh"]
    proc = subprocess.run(guest)
    for src in sorted(out.glob("screen-*.xwd")):
        label = src.stem.removeprefix("screen-")
        if src.stat().st_size:
            subprocess.run(["convert",src,destination/(label+".png")],check=True)
            shutil.copyfile(out/("windows-"+label+".txt"),destination/(label+"-tree.txt"))
    for name in ("observation.log","release.log","copter.log","initial-user-config.xml","capture.sh"):
        if (out/name).is_file(): shutil.copyfile(out/name,destination/name)
    for src in profile.rglob("*.tlog"):
        with src.open("rb") as f, gzip.open(destination/"vehicle.tlog.gz","wb") as g:
            shutil.copyfileobj(f,g)
    subprocess.run([sys.executable,ROOT/"gui-original-mono-evidence-20261122/runtime/compare_archive.py",archive,app,destination/"archive-comparison.json"],check=True)
    proc.check_returncode()

if __name__ == "__main__":
    if "--one-cpu" in sys.argv[2:]:
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    run(Path(sys.argv[1]), "--interp" in sys.argv[2:])
