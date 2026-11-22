"""Read the original assembly's page registrations as metadata without running the application."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
NAMES=("ConfigTradHeli4","ConfigFrameType","ConfigHWCompass","ConfigAntennaTracker","ConfigREPL","ConfigArduplane","ConfigArdurover",
       "ConfigFriendlyParams","ConfigFriendlyParamsAdv","ConfigOSD","ConfigAteryxSensors","ConfigAteryx")


def release_il():
    compiler=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as workspace, ZipFile(ROOT/"mission-planner-portable.zip") as archive:
        tmp=Path(workspace)
        app=archive.read("MissionPlanner.exe")
        assert hashlib.sha256(app).hexdigest()=="a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
        (tmp/"MissionPlanner.exe").write_bytes(app)
        shutil.copyfile(ROOT/"research-tools/Mono.Cecil.dll",tmp/"Mono.Cecil.dll")
        subprocess.run([compiler,"/nologo","/r:Mono.Cecil.dll","/out:inspect.exe",str(HERE/"Registrations.cs")],cwd=tmp,check=True)
        return subprocess.check_output([str(tmp/"inspect.exe"),"MissionPlanner.exe",*NAMES],cwd=tmp,text=True)


if __name__=="__main__":
    result=release_il()
    if sys.argv[1:]==["--record"]:
        (HERE/"release-il.txt").write_text(result,encoding="utf-8",newline="\n")
    assert result==(HERE/"release-il.txt").read_text()
    print("Confirmed 13 registration sites across 12 page types.")
