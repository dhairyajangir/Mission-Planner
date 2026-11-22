"""Disconnected release in a private X desktop; replay only previously observed planner actions."""
import argparse
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
WORK=Path("/tmp/mission-planner-original-gui-nov21")
BASE=ROOT/"gui-original-mono-evidence-20261122"
def run(interactive=False):
    dst=HERE/("session" if interactive else "replay")
    dst.mkdir(exist_ok=True)
    observer=dst/"input"
    observer.mkdir(exist_ok=True)
    if not interactive:
        if list(observer.iterdir()): raise ValueError("Use an empty replay workspace")
        steps=(HERE/"actions.tsv").read_text().splitlines()
        delays=json.loads((HERE/"replay-delays.json").read_text())
        assert len(steps)==len(delays)
    guestroot=WORK/"root"
    with tempfile.TemporaryDirectory(prefix="app-grid-",dir=WORK) as raw_app,tempfile.TemporaryDirectory(prefix="out-grid-",dir=WORK) as raw_out:
        app,out=Path(raw_app),Path(raw_out)
        subprocess.run(["unzip","-qo",ROOT/"mission-planner-portable.zip","-d",app],check=True)
        shutil.copyfile(HERE/"example.poly",out/"example.poly")
        startup=(BASE/"disconnected/capture.sh").read_text().split("# An operator reads")[0]
        startup=startup.replace('Xvfb "$DISPLAY" -screen','mkdir -p /tmp/fb\nXvfb "$DISPLAY" -fbdir /tmp/fb -screen')
        startup=startup.replace('    xwd -silent -root -out "/evidence/screen-$1.xwd"','    cp /tmp/fb/Xvfb_screen0 "/evidence/screen-$1.tmp"\n    mv "/evidence/screen-$1.tmp" "/evidence/screen-$1.xwd"')
        startup=startup.replace('    xwininfo -root -tree > "/evidence/windows-$1.txt"','    for attempt in {1..6}; do xwininfo -root -tree > "/evidence/windows-$1.txt" && break; sleep 1; done')
        startup=startup.replace("i<100;i++","i<220;i++").replace("mono MissionPlanner.exe","mono --interp MissionPlanner.exe")
        (out/"capture.sh").write_text(startup+(HERE/"actions.sh").read_text())
        os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
        cmd=[guestroot/"usr/bin/bwrap","--die-with-parent","--new-session","--unshare-all","--cap-drop","ALL","--clearenv",
            "--ro-bind",guestroot,"/","--proc","/proc","--dev","/dev","--tmpfs","/tmp","--tmpfs","/home/test","--tmpfs","/var/lib/xkb",
            "--bind",app,"/opt/mp","--bind",out,"/evidence","--ro-bind",observer,"/tmp/observer","--chdir","/opt/mp",
            "--setenv","HOME","/home/test","--setenv","USER","test","--setenv","LANG","C.UTF-8","--setenv","PATH","/usr/bin:/bin",
            "--setenv","XDG_CONFIG_HOME","/home/test/.config","--setenv","XDG_DATA_HOME","/home/test/.local/share","--setenv","DISPLAY",":58",
            "--setenv","SKIP_STARTUP_PLUGINS","2","--setenv","LIBGL_ALWAYS_SOFTWARE","1","/bin/bash","/evidence/capture.sh"]
        proc=subprocess.Popen(cmd)
        seen=set()
        next_step=0
        due=None
        while True:
            for f in out.glob("screen-*.xwd"):
                if f in seen: continue
                subprocess.run(["convert",f,dst/(f.stem+".png")],check=True)
                tree=out/("windows-"+f.stem[7:]+".txt")
                if tree.exists(): shutil.copyfile(tree,dst/tree.name)
                seen.add(f)
                print(f.stem,flush=True)
                if not interactive and len(seen)>next_step and next_step<len(steps):
                    due=time.monotonic()+delays[next_step]
            if not interactive and due is not None and time.monotonic()>=due:
                command=observer/("step-"+str(next_step+1))
                tmp=command.with_suffix(".tmp")
                tmp.write_text(steps[next_step]+"\n")
                tmp.replace(command)
                next_step+=1
                due=None
            if proc.poll() is not None: break
            time.sleep(.7)
        for n in ["actions.tsv","observation.log","release.log","initial-user-config.xml","capture.sh"]:
            if (out/n).exists(): shutil.copyfile(out/n,dst/n)
        subprocess.run([sys.executable,BASE/"runtime/compare_archive.py",ROOT/"mission-planner-portable.zip",app,dst/"archive-comparison.json"],check=True)
        if proc.returncode: raise SystemExit(proc.returncode)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--interactive",action="store_true")
    args=parser.parse_args()
    run(args.interactive)
