"""Compare three layout presets and two local custom fixtures in the pinned release library."""
import argparse
import csv
import hashlib
import io
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULT = HERE / "profiles.csv"


def run_component():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with TemporaryDirectory() as folder, ZipFile(ROOT / "mission-planner-portable.zip") as archive:
        work = Path(folder)
        for filename in archive.namelist():
            if Path(filename).name == filename and filename.lower().endswith(".dll"):
                (work / filename).write_bytes(archive.read(filename))
        subprocess.run([compiler, "/nologo", "/r:" + str(compiler.parent / "netstandard.dll"), "/r:MissionPlanner.Utilities.dll", "/out:probe.exe",
                        HERE / "ReadProfile.cs"], cwd=work, check=True)
        return subprocess.check_output([work / "probe.exe"], cwd=work, text=True)


def verify():
    with ZipFile(ROOT / "mission-planner-portable.zip") as archive:
        assert not any(name.lower().endswith("custom.displayview") for name in archive.namelist())
        digest = hashlib.sha256(archive.read("MissionPlanner.Utilities.dll")).hexdigest()
        assert digest in (ROOT / "copter-advanced-menu-registration/hashes.txt").read_text()
    rows = list(csv.DictReader(io.StringIO(RESULT.read_text())))
    assert len(rows) == 6
    states = {row["fixture"]: row for row in rows}
    for name in ("constructor", "basic", "advanced", "custom-absent", "custom-incomplete-xml"):
        assert states[name]["standard_params"] == states[name]["advanced_params"] == "False"
    assert states["custom-absent"]["name"] == "Advanced"
    assert states["custom-incomplete-xml"]["advanced"] == "False"
    custom = states["custom-xml"]
    assert custom["name"] == "Custom" and custom["standard_params"] == custom["advanced_params"] == "True"
    source = ROOT / "mission-planner-1.3.83-source"
    planner = (source / "GCSViews/ConfigurationView/ConfigPlanner.cs").read_text(encoding="utf-8-sig")
    assert "MainV2.DisplayConfiguration = MainV2.DisplayConfiguration.Custom();" in planner
    startup = (source / "MainV2.cs").read_text(encoding="utf-8-sig")
    saved = startup.split('DisplayConfiguration = Settings.Instance.GetDisplayView("displayview");', 1)[1].split("catch", 1)[0]
    for setting in ("displayStandardParams = false", "displayAdvancedParams = false", "displayFullParamList = true"):
        assert setting in saved
    return {"fixtures": len(states), "custom_standard": custom["standard_params"], "custom_advanced": custom["advanced_params"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--capture", action="store_true")
    modes.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.capture:
        RESULT.write_text(run_component(), encoding="utf8", newline="\n")
    if args.replay:
        assert run_component() == RESULT.read_text()
    print(verify())
