"""Replay released area and grid functions on four nonempty synthetic lists."""
import argparse
import csv
import hashlib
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
RECORD = HERE / "observations.json"


def capture():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as scratch, ZipFile(ARCHIVE) as archive:
        work = Path(scratch)
        for name in archive.namelist():
            if "/" not in name and name.lower().endswith((".dll", "missionplanner.exe", "missionplanner.exe.config")):
                (work / name).write_bytes(archive.read(name))
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "area.exe.config")
        refs = ["MissionPlanner.Utilities.dll", "GMap.NET.Core.dll", str(compiler.with_name("netstandard.dll"))]
        subprocess.run([compiler, "/nologo", "/out:area.exe", *["/r:" + ref for ref in refs],
                        HERE / "AreaProbe.cs"], cwd=work, check=True)
        run = subprocess.run([work / "area.exe"], cwd=work, capture_output=True, timeout=45, text=True)
        if run.returncode:
            raise RuntimeError(run.stderr[-2500:])
        rows = {}
        for line in run.stdout.splitlines():
            if not line.startswith("CASE\t"):
                continue
            _, shape, closure, before, after, area, repeat, changed, prefix, grid_before, grid_after, after2 = line.split("\t")
            rows[shape + "_" + closure] = dict(input_count=int(before), after_count=int(after), area_m2=float(area),
                repeat_area_m2=float(repeat), enumerator_invalidated=changed=="True", prefix_objects_retained=prefix=="True",
                grid_count_before=int(grid_before), grid_count_after=int(grid_after), repeat_count=int(after2))
        hashes = {name: hashlib.sha256((work/name).read_bytes()).hexdigest()
                  for name in ("MissionPlanner.exe", "MissionPlanner.Utilities.dll", "GMap.NET.Core.dll")}
    return {"rows": rows, "assemblies": hashes}


def verify(record=None):
    record = record if record is not None else json.loads(RECORD.read_text())
    with ZipFile(ARCHIVE) as archive:
        for name, digest in record["assemblies"].items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == digest
    assert set(record["assemblies"]) == {"MissionPlanner.exe", "MissionPlanner.Utilities.dll", "GMap.NET.Core.dll"}
    rows = record["rows"]
    for shape in ("line", "rectangle"):
        n = 2 if shape == "line" else 4
        for closure in ("open", "closed"):
            row = rows[shape + "_" + closure]
            assert row["input_count"] == n + int(closure == "closed")
            assert row["after_count"] == row["repeat_count"] == n
            assert row["enumerator_invalidated"] and row["prefix_objects_retained"]
            assert row["repeat_area_m2"] == row["area_m2"] == rows[shape + "_open"]["area_m2"]
            if shape == "line":
                assert row["area_m2"] == 0.0 and row["grid_count_after"] > 0
            else:
                assert 30_000 < row["area_m2"] < 34_000 and row["grid_count_after"] > 0
            assert row["grid_count_before"] == row["grid_count_after"]
    with (ROOT / "coverage/golden/grid-edge-cases.csv").open() as f:
        gold = next(r for r in csv.DictReader(f) if r["name"] == "two-points")
    assert gold["points"] == "20" and gold["outcome"] == "OK"
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--capture", action="store_true")
    mode.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.capture or args.replay:
        data = capture()
        verify(data)
        if args.capture:
            RECORD.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
        else:
            assert data == json.loads(RECORD.read_text())
    print(json.dumps(verify(), indent=2))
