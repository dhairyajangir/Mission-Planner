"""Exercise the pinned release's modern frame class/type page with a local, closed-link cache."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ARCHIVE = ROOT / "mission-planner-portable.zip"
EXPECTED = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(record=False):
    assert digest(ARCHIVE) == EXPECTED
    with tempfile.TemporaryDirectory(prefix="mp-frame-class-display-") as tmp:
        folder = Path(tmp)
        with ZipFile(ARCHIVE) as archive:
            for item in archive.namelist():
                if "/" not in item and "\\" not in item and item.lower().endswith((".dll", ".exe", ".exe.config")):
                    archive.extract(item, folder)
        exe = folder / "FrameClassDisplay.exe"
        csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        names = ["MissionPlanner.exe", "MAVLink.dll", "Interfaces.dll", "MissionPlanner.ArduPilot.dll", "MissionPlanner.Comms.dll", "MissionPlanner.Controls.dll", "MissionPlanner.Utilities.dll"]
        compiler = [csc, "/nologo", "/out:" + str(exe), "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll", "/r:" + str(csc.parent / "netstandard.dll")]
        subprocess.run(compiler + ["/r:" + str(folder / n) for n in names] + [HERE / "FrameClassDisplay.cs"], check=True, cwd=folder)
        shutil.copyfile(folder / "MissionPlanner.exe.config", folder / "FrameClassDisplay.exe.config")
        try:
            result = subprocess.run([exe, folder], cwd=folder, capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(f"Timeout; captured stdout={error.stdout!r} stderr={error.stderr!r}") from error
        if result.returncode:
            raise RuntimeError((result.stdout + result.stderr)[-3500:])
        lines = result.stdout.splitlines()
        data = [line for line in lines if line.startswith(("case\t", "baseline\t", "missing_class\t", "missing_type\t", "restored_fresh\t", "restored_same_instance\t"))]
        rows = list(csv.DictReader(io.StringIO("\n".join(data)), delimiter="\t"))
        assert len(rows) == 5, result.stdout
        observation = {"archive_sha256": EXPECTED, "mission_planner_exe_sha256": digest(folder / "MissionPlanner.exe"), "rows": rows}
        for row in rows:
            name = row["case"] + ".png"
            if record:
                shutil.copyfile(folder / name, HERE / name)
        if record:
            images = {r["case"] + ".png": digest(HERE / (r["case"] + ".png")) for r in rows}
            (HERE / "results.json").write_text(json.dumps({"runtime": observation, "images": images}, indent=2) + "\n")
        else:
            saved = json.loads((HERE / "results.json").read_text())
            assert saved["runtime"] == observation
        return observation


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    print(json.dumps(run(parser.parse_args().record), indent=2))
