"""Call only the released Results(string) method on the retained XML."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from replay import HERE, digest

REPORT = HERE / "observed/report.xml"
PORTABLE = HERE.parent / "mission-planner-portable.zip"
RECORD = HERE / "observed/reader.json"


def capture():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as temp, ZipFile(PORTABLE) as archive:
        work = Path(temp)
        for name in archive.namelist():
            if Path(name).name == name and (name.lower().endswith(".dll") or name in
                    ("MissionPlanner.exe", "MissionPlanner.exe.config")):
                (work / name).write_bytes(archive.read(name))
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "probe.exe.config")
        subprocess.run([str(compiler), "/nologo", "/out:probe.exe", "/r:System.Web.Extensions.dll",
                        str(HERE / "ReadRelease.cs")], cwd=work, check=True)
        run = subprocess.run([str(work / "probe.exe"), str(REPORT)], cwd=work, check=True,
                             capture_output=True, text=True, timeout=45)
        data = json.loads(run.stdout)
        data["report_sha256"] = digest(REPORT)
        data["assembly_sha256"] = hashlib.sha256(archive.read("MissionPlanner.exe")).hexdigest()
        return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    options = parser.parse_args()
    data = capture()
    if options.record:
        RECORD.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    elif data != json.loads(RECORD.read_text(encoding="utf-8")):
        raise ValueError("Release reader result changed")
    print(f"Returned {len(data['rows'])} results; final row {data['rows'][-1]['name']}")
