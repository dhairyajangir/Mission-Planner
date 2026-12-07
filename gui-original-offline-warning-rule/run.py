"""Add and save a warning through the stock GUI, then reopen it in a fresh process."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WORK = Path("/tmp/mission-planner-original-gui-nov21")
BASE = REPO/"gui-original-mono-evidence-20261122"


def run(dest):
    dest.mkdir(parents=True,exist_ok=False)
    app = Path(tempfile.mkdtemp(prefix="app-warning-rule-",dir=WORK))
    out = Path(tempfile.mkdtemp(prefix="warning-rule-",dir=WORK/"results"))
    print(out,flush=True)
    os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
    archive = REPO/"mission-planner-portable.zip"
    subprocess.run(["unzip","-qo",archive,"-d",app],check=True)
    startup=(BASE/"disconnected/capture.sh").read_text().split("# An operator reads")[0]
    startup=startup.replace('Xvfb "$DISPLAY" -screen','mkdir -p /tmp/fb\nXvfb "$DISPLAY" -fbdir /tmp/fb -screen')
    (out/"capture.sh").write_text(startup+(HERE/"actions.sh").read_text())
    guest=[WORK/"root/usr/bin/bwrap","--die-with-parent","--new-session","--unshare-all","--cap-drop","ALL",
           "--clearenv","--ro-bind",WORK/"root","/","--proc","/proc","--dev","/dev","--tmpfs","/tmp",
           "--tmpfs","/home/test","--tmpfs","/var/lib/xkb","--bind",app,"/opt/mp","--bind",out,"/evidence",
           "--chdir","/opt/mp","--setenv","HOME","/home/test","--setenv","USER","test","--setenv","LANG","C.UTF-8",
           "--setenv","PATH","/usr/bin:/bin","--setenv","XDG_CONFIG_HOME","/home/test/.config",
           "--setenv","XDG_DATA_HOME","/home/test/.local/share","--setenv","DISPLAY",":65",
           "--setenv","SKIP_STARTUP_PLUGINS","2","--setenv","LIBGL_ALWAYS_SOFTWARE","1","/bin/bash","/evidence/capture.sh"]
    completed=subprocess.run(guest)
    for src in out.glob("*.xwd"):
        if src.stat().st_size:
            subprocess.run(["convert",src,dest/(src.stem+".png")],check=True)
    for pattern in ("windows-*.txt","manager-*.txt","release*.log","warnings-*.xml","observation.log","initial-user-config.xml","capture.sh"):
        for src in out.glob(pattern):
            shutil.copyfile(src,dest/src.name)
    subprocess.run([sys.executable,BASE/"runtime/compare_archive.py",archive,app,dest/"archive-comparison.json"],check=True)
    completed.check_returncode()


if __name__=="__main__":
    run(Path(sys.argv[1]))
