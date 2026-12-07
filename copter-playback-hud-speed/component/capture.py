"""Render a fresh local HUD instance per input, printing its speed-property readback."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def capture():
    output = HERE / "observed"
    output.mkdir(exist_ok=False)
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory(prefix="stock-hud-speed-") as name:
        work = Path(name)
        with ZipFile(ROOT / "mission-planner-portable.zip") as release:
            for item in release.namelist():
                if "/" not in item and item.lower().endswith((".dll",".dll.config","missionplanner.exe.config")):
                    with release.open(item) as source, (work/item).open("wb") as dest:
                        shutil.copyfileobj(source,dest)
        shutil.copyfile(work/"MissionPlanner.exe.config", work/"probe.exe.config")
        subprocess.run([compiler,"/nologo","/out:probe.exe","/r:Microsoft.CSharp.dll","/r:System.Drawing.dll",
                        HERE/"HudSpeedProbe.cs"],cwd=work,check=True)
        subprocess.run([work/"probe.exe",output],cwd=work,check=True,timeout=90)
        names = ("MissionPlanner.Controls.dll","MissionPlanner.Utilities.dll","MissionPlanner.exe.config")
        hashes = {n: hashlib.sha256((work/n).read_bytes()).hexdigest() for n in names}
        (output/"release.json").write_text(json.dumps(hashes,indent=2)+"\n")


if __name__ == "__main__":
    capture()
