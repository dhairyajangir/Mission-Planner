"""Run the stock GeoPackage point callback with empty, in-memory PLAN and DATA overlays."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import zipfile

from verify import HERE, PORTABLE, ROOT, ZIP_SHA, make_input, sha


def capture():
    if sha(PORTABLE.read_bytes()) != ZIP_SHA:
        raise ValueError("The portable ZIP differs from the pinned release")
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        with zipfile.ZipFile(PORTABLE) as release:
            release.extractall(scratch)
        probe = scratch / "PointCallback.exe"
        libraries = ["MissionPlanner.exe", "MissionPlanner.Utilities.dll", "MissionPlanner.Controls.dll",
                     "GDAL.NET.dll", "GMap.NET.Drawing.dll", "GMap.NET.Core.dll", "MAVLink.dll",
                     "Interfaces.dll", "GeoUtility.dll", "netstandard.dll"]
        subprocess.run([str(compiler), "/nologo", "/platform:x64", "/out:" + str(probe),
                        "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
                        *["/r:" + lib for lib in libraries], str(HERE / "PointCallback.cs")],
                       check=True, cwd=scratch)
        shutil.copyfile(scratch / "MissionPlanner.exe.config", probe.with_suffix(".exe.config"))
        sample = scratch / "sample.gpkg"
        make_input(sample)
        run = subprocess.run([str(probe), str(sample)], cwd=scratch, capture_output=True, text=True, timeout=45)
        if run.returncode:
            raise RuntimeError(run.stdout + run.stderr)
        fields = [line.split("\t") for line in run.stdout.splitlines() if "\t" in line]
        result = {name: values for name, *values in fields}
        if len(result) != len(fields):
            raise ValueError("Duplicate probe output field")
        return result


def verify(result):
    index = ROOT / "mission-planner-binary-evidence/rea-main-index.sqlite"
    query = """SELECT il_offset, opcode, target_declaring_type, target_name
               FROM calls WHERE caller_token = ? ORDER BY il_offset"""
    with sqlite3.connect(index.resolve().as_uri() + "?mode=ro", uri=True) as db:
        calls = list(db.execute(query, ("0x06000c54",)))
    expected_calls = [
        (1, "call", "GDAL.point", "op_Implicit"),
        (6, "newobj", "MissionPlanner.Utilities.PointLatLngAlt", ".ctor"),
        (11, "call", "MissionPlanner.Utilities.PointLatLngAlt", "op_Implicit"),
        (17, "newobj", "GMap.NET.WindowsForms.Markers.GMarkerGoogle", ".ctor"),
        (34, "callvirt", "System.Collections.ObjectModel.Collection`1", "Add"),
        (51, "callvirt", "System.Collections.ObjectModel.Collection`1", "Add"),
    ]
    if calls != expected_calls:
        raise ValueError("The stock point callback call sequence differs from the retained index")
    expected = {"before": ["0", "0"], "after": ["1", "1"],
                "marker": ["GMarkerGoogle", "12.5", "-7.25", "True"],
                "constructor": ["12.5", "-7.25"], "implicit_array": ["-7.25", "12.5"]}
    if result != expected:
        raise ValueError(f"Unexpected release callback observations: {result}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--capture", action="store_true")
    group.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    saved = HERE / "point-callback.json"
    if args.capture or args.replay:
        live = capture()
        verify(live)
        if args.capture:
            with saved.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(live, indent=2) + "\n")
        elif json.loads(saved.read_bytes()) != live:
            raise ValueError("The repeated callback differs from the saved observation")
    verify(json.loads(saved.read_bytes()))
    print("Stock point callback added the same marker to both overlays at latitude 12.5, longitude -7.25.")
