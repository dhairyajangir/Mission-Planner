"""Extract both compiled methods from the original portable program without loading it as an application."""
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
APP="a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"


def inspect(scan_references=False):
    compiler=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as work, ZipFile(ROOT/"mission-planner-portable.zip") as archive:
        temp=Path(work)
        app=archive.read("MissionPlanner.exe")
        assert hashlib.sha256(app).hexdigest()==APP
        (temp/"MissionPlanner.exe").write_bytes(app)
        shutil.copyfile(ROOT/"research-tools/Mono.Cecil.dll",temp/"Mono.Cecil.dll")
        subprocess.run([compiler, "/nologo", "/r:Mono.Cecil.dll", "/r:System.IO.Compression.dll",
                        "/r:System.IO.Compression.FileSystem.dll", "/out:inspect.exe",
                        HERE/"InspectRelease.cs", HERE/"ReportReferences.cs"], cwd=temp, check=True)
        if scan_references:
            return subprocess.check_output([temp/"inspect.exe", "--report-references",
                                            ROOT/"mission-planner-portable.zip"], cwd=temp, text=True)
        return "SHA256 "+APP+"\n"+subprocess.check_output([temp/"inspect.exe",temp/"MissionPlanner.exe"],cwd=temp,text=True)


if __name__=="__main__":
    result=inspect()
    if sys.argv[1:]==["--record"]:
        (HERE/"release-methods.txt").write_text(result,encoding="utf-8",newline="\n")
    assert result==(HERE/"release-methods.txt").read_text()
    print("Confirmed both released method bodies.")
