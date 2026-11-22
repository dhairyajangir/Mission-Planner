"""Display archived XML with the original report component in a private, offline Xvfb guest."""
from pathlib import Path
import argparse
import shutil
import subprocess
import tempfile
from zipfile import ZipFile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
GUEST=Path("/tmp/mission-planner-original-gui-nov21/root")
def run(out):
    with tempfile.TemporaryDirectory(prefix="report-window-") as tmp:
        d=Path(tmp)
        with ZipFile(ROOT/"mission-planner-portable.zip") as z:
            for n in z.namelist():
                if "/" not in n and (n.lower().endswith(".dll") or n in ("MissionPlanner.exe","MissionPlanner.exe.config")):
                    (d/n).write_bytes(z.read(n))
        shutil.copyfile(d/"MissionPlanner.exe.config",d/"report.exe.config")
        shutil.copyfile(ROOT/"sitl-evidence/loganalyzer-run/analysis.xml", d/"analysis.xml")
        for name in ("ReportWindow.cs","capture.sh"): shutil.copyfile(HERE/name,d/name)
        cmd=[GUEST/"usr/bin/bwrap","--die-with-parent","--new-session","--unshare-all","--cap-drop","ALL","--clearenv",
            "--ro-bind",GUEST,"/","--proc","/proc","--dev","/dev","--tmpfs","/tmp","--tmpfs","/home/test","--tmpfs","/var/lib/xkb",
            "--bind",d,"/opt/mp","--chdir","/opt/mp","--setenv","HOME","/home/test","--setenv","LANG","C.UTF-8","--setenv","PATH","/usr/bin:/bin",
            "--setenv","DISPLAY",":29","/bin/bash","capture.sh"]
        subprocess.run(cmd,check=True,timeout=100)
        for name in ("report-text.txt","runtime.txt","interfaces.txt","mono-version.txt",
                     "top-position.txt","bottom-position.txt","selected-position.txt","plain-position.txt","top-geometry.txt","bottom-geometry.txt","selected-geometry.txt","plain-geometry.txt"):
            shutil.copyfile(d/name,out/name)
        for stage in ("top","bottom","selected","plain"):
            subprocess.run(["convert",d/(stage+".xwd"),out/(stage+".png")],check=True)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=HERE)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    run(args.out)
