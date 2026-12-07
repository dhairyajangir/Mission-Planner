"""Capture the stock Compass page's Use Compass 3 checkbox with an isolated parameter cache."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
from xml.etree import ElementTree
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ZIP_SHA = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
NAMES = ("present", "removed_reused", "absent_fresh", "restored_reused")
FIELDS = ("case", "primary_present", "alias_present", "text", "param_name", "visible", "enabled",
          "check_state", "reference_param", "reference_state", "reference_enabled", "memory_open",
          "input_bytes", "transport_write_calls", "packets_received", "packets_sent")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(record):
    path = ROOT / "mission-planner-portable.zip"
    assert sha(path.read_bytes()) == ZIP_SHA
    with tempfile.TemporaryDirectory() as tmp, ZipFile(path) as archive:
        work = Path(tmp)
        for name in archive.namelist():
            if "/" not in name and name.lower().endswith((".dll", "missionplanner.exe", "missionplanner.exe.config")):
                archive.extract(name, work)
        metadata = ElementTree.fromstring(archive.read("ParameterMetaDataBackup.xml"))
        for key in ("COMPASS_CAL_FIT", "COMPASS_ORIENT"):
            (work / (key + ".txt")).write_text(metadata.findtext("ArduCopter2/" + key + "/Values"), encoding="utf-8")
        source = runpy.run_path(str(ROOT / "copter-battery-selector-binding/replay.py"))["transport_source"]()
        (work / "MemorySerial.cs").write_text(source, encoding="utf-8")
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "probe.exe.config")
        compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        stock = ["MissionPlanner.exe", "MAVLink.dll", "Interfaces.dll", "MissionPlanner.ArduPilot.dll",
                 "MissionPlanner.Controls.dll", "MissionPlanner.Utilities.dll", "MissionPlanner.Comms.dll"]
        refs = stock + ["System.Drawing.dll", "System.Windows.Forms.dll", str(compiler.parent / "netstandard.dll")]
        subprocess.run([compiler, "/nologo", "/out:probe.exe", *["/r:" + ref for ref in refs],
                        work / "MemorySerial.cs", HERE / "CompassBinding.cs"], cwd=work, check=True)
        process = subprocess.run([work / "probe.exe"], cwd=work, capture_output=True, text=True, timeout=30)
        if process.returncode:
            raise RuntimeError(process.stderr[-3500:])
        rows = [dict(zip(FIELDS, line.split("\t")[1:], strict=True)) for line in process.stdout.splitlines()
                if line.startswith("OBS\t")]
        assert tuple(row["case"] for row in rows) == NAMES
        artifacts = {}
        for name in NAMES:
            for suffix in (".png", ".tsv"):
                filename = name + suffix
                data = (work / filename).read_bytes()
                # Retain trees using canonical LF even if Git checks the fixture out with CRLF.
                if suffix == ".tsv":
                    data = data.replace(b"\r\n", b"\n")
                artifacts[filename] = sha(data)
                if record:
                    (HERE / filename).write_bytes(data)
        observation = {"zip_sha256": ZIP_SHA, "release_members": {name: sha(archive.read(name))
                       for name in stock + ["ParameterMetaDataBackup.xml"]}, "rows": rows, "artifacts": artifacts}
        target = HERE / "results.json"
        if record:
            target.write_text(json.dumps(observation, indent=2) + "\n", encoding="utf-8")
        else:
            assert observation == json.loads(target.read_text())
        print("Compared four stock Compass checkbox states.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    run(parser.parse_args().record)
