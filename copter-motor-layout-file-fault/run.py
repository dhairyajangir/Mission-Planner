"""Run three fresh disconnected component instances in the prepared offline Mono guest."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
GUEST=Path("/tmp/mission-planner-original-gui-nov21/root")

def run():
    with tempfile.TemporaryDirectory(prefix="mp-layout-display-") as temp:
        base=Path(temp)
        app=base/"release"
        evidence=base/"evidence"
        evidence.mkdir()
        for name in ("capture.sh","Display.cs"): shutil.copyfile(HERE/name,evidence/name)
        archive=ROOT/"mission-planner-portable.zip"
        with ZipFile(archive) as z:
            z.extractall(app)
            hashes={n:hashlib.sha256(z.read(n)).hexdigest() for n in ["MissionPlanner.exe","APMotorLayout.json"]}
        assert hashes["MissionPlanner.exe"]=="a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
        result=subprocess.run([GUEST/"usr/bin/bwrap","--die-with-parent","--new-session","--unshare-all","--cap-drop","ALL","--clearenv",
            "--ro-bind",GUEST,"/","--proc","/proc","--dev","/dev","--tmpfs","/tmp","--tmpfs","/home/test","--tmpfs","/var/lib/xkb",
            "--bind",app,"/opt/mp","--bind",evidence,"/evidence","--chdir","/opt/mp",
            "--setenv","HOME","/home/test","--setenv","LANG","C.UTF-8","--setenv","PATH","/usr/bin:/bin","--setenv","DISPLAY",":29",
            "/bin/bash","/evidence/capture.sh"],timeout=180)
        for f in evidence.iterdir():
            if f.suffix in [".txt",".log"] and f.stat().st_size: shutil.copyfile(f,HERE/f.name)
            if f.suffix==".xwd": subprocess.run(["convert",f,HERE/(f.stem+".png")],check=True)
        result.check_returncode()
        assert hashes["APMotorLayout.json"]==hashlib.sha256((app/"APMotorLayout.json").read_bytes()).hexdigest()
        subprocess.run(["python3",ROOT/"gui-original-mono-evidence-20261122/runtime/compare_archive.py",archive,app,HERE/"archive-comparison.json"],check=True)
        (HERE/"input-hashes.json").write_text(json.dumps(hashes,indent=2)+"\n")

if __name__=="__main__": run()
