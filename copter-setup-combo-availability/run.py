"""Run an offscreen Windows Forms component comparison using the pinned release ZIP."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
ARCHIVE = REPO / "mission-planner-portable.zip"
EXPECTED = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"

def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def run(check):
    if sha(ARCHIVE) != EXPECTED:
        raise ValueError("Release archive differs")
    source = REPO / "mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigHWAirspeed.cs"
    options = re.findall(r'options\.Add\(new KeyValuePair<int, string>\((\d+), "([^"]+)"\)\);', source.read_text())
    if len(options) != 14:
        raise ValueError("Opened source has a different pin option list")
    with tempfile.TemporaryDirectory(prefix="mp-combo-") as name:
        temp = Path(name)
        bin_dir = temp / "release"
        with ZipFile(ARCHIVE) as archive:
            # Top-level release assemblies and their normal binding configuration.
            for entry in archive.namelist():
                if "/" not in entry and "\\" not in entry and entry.lower().endswith((".dll", ".exe", ".exe.config")):
                    archive.extract(entry, bin_dir)
        opts = temp / "options.tsv"
        opts.write_text("".join(key+"\t"+label+"\n" for key,label in options), encoding="utf-8")
        csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        exe = bin_dir / "ComboAvailability.exe"
        subprocess.run([csc, "/nologo", "/target:exe", "/out:"+str(exe), "/r:System.Drawing.dll",
                        "/r:System.Windows.Forms.dll", ROOT/"ComboAvailability.cs"], check=True)
        shutil.copyfile(bin_dir / "MissionPlanner.exe.config", bin_dir / "ComboAvailability.exe.config")
        capture = subprocess.run([exe, opts, temp], cwd=bin_dir, capture_output=True, text=True, timeout=45)
        if capture.returncode:
            raise RuntimeError(capture.stdout + capture.stderr)
        rows = list(csv.DictReader(io.StringIO(capture.stdout), delimiter="\t"))
        if len(rows) != 3 or any(r["write_events"] != "0" for r in rows):
            raise ValueError(f"Unexpected bindings or updates: {rows}")
        targets = [("fresh_present", "True", "12", "15", "Pixhawk Analog AS Port"),
                   ("fresh_absent", "False", "0", "0", "APM 2 analog pin 0"),
                   ("rebound_absent", "True", "0", "0", "APM 2 analog pin 0")]
        for row, target in zip(rows, targets):
            found = tuple(row[k] for k in ("case", "enabled", "index", "key", "text"))
            if found != target or (row["visible"], row["items"], row["parameter"]) != ("True", "14", "ARSPD_PIN"):
                raise ValueError(f"Unexpected pin binding: {row}")
        raster = dict(zip(("width", "height", "fresh_absent_pixels_different_from_present",
                           "rebound_absent_pixels_different_from_present"),
                          map(int, (temp / "raster.tsv").read_text().split())))
        result = {"archive_sha256": EXPECTED, "mission_planner_exe_sha256": sha(bin_dir / "MissionPlanner.exe"),
                  "mavlink_dll_sha256": sha(bin_dir / "MAVLink.dll"), "options": len(options), "rows": rows,
                  "offscreen_raster": raster}
        evidence = ROOT / "results.json"
        if check:
            saved = json.loads(evidence.read_text())
            if result != saved["runtime"]:
                raise ValueError("Runtime observations differ from saved evidence")
            if any(sha(ROOT / k) != v for k,v in saved["image_sha256"].items()):
                raise ValueError("Retained image changed")
        else:
            images = {}
            for r in rows:
                filename = r["case"] + ".png"
                shutil.copyfile(temp / filename, ROOT / filename)
                images[filename] = sha(ROOT / filename)
            evidence.write_text(json.dumps({"runtime": result, "image_sha256": images}, indent=2)+"\n", encoding="utf-8")
        print(capture.stdout.strip())

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    run(parser.parse_args().check)
