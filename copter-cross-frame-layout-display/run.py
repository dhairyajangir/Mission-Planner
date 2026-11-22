"""Render isolated stock Hexa and Octa components against complete and single-entry-omitted tables."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from xml.etree import ElementTree
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ARCHIVE = ROOT / "mission-planner-portable.zip"
ZIP_SHA = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
FRAMES = {"hexa": 2, "octa": 3}
PHASES = ("baseline", "without_hexa", "without_octa", "restored")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fixture(original, phase):
    if phase in ("baseline", "restored"):
        return original
    target = FRAMES[phase.removeprefix("without_")]
    document = json.loads(original)
    entire = document["layouts"]
    document["layouts"] = [entry for entry in entire if (entry["Class"], entry["Type"]) != (target, 0)]
    assert len(document["layouts"]) + 1 == len(entire)
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode()


def run(record):
    assert sha(ARCHIVE.read_bytes()) == ZIP_SHA
    with tempfile.TemporaryDirectory(prefix="cross-frame-display-") as directory, ZipFile(ARCHIVE) as release:
        work = Path(directory)
        for name in release.namelist():
            if "/" not in name and name.lower().endswith((".dll", "missionplanner.exe", "missionplanner.exe.config")):
                release.extract(name, work)
        metadata = ElementTree.fromstring(release.read("ParameterMetaDataBackup.xml"))
        for key in ("FRAME_CLASS", "FRAME_TYPE"):
            (work / (key + ".txt")).write_text(metadata.findtext("ArduCopter2/" + key + "/Values"), encoding="utf8")
        compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        dlls = ["MissionPlanner.exe", "MAVLink.dll", "Interfaces.dll", "MissionPlanner.ArduPilot.dll",
                "MissionPlanner.Comms.dll", "MissionPlanner.Controls.dll", "MissionPlanner.Utilities.dll"]
        refs = dlls + ["System.Windows.Forms.dll", "System.Drawing.dll", str(compiler.with_name("netstandard.dll"))]
        subprocess.run([compiler, "/nologo", "/out:display.exe", *["/r:" + ref for ref in refs], HERE / "FrameDisplay.cs"],
                       cwd=work, check=True)
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "display.exe.config")
        observation = {"archive_sha256": ZIP_SHA, "members": {n: sha(release.read(n)) for n in dlls +
                       ["APMotorLayout.json", "MissionPlanner.exe.config", "ParameterMetaDataBackup.xml"]}, "cases": {}}
        layout = work / "APMotorLayout.json"
        original = release.read(layout.name)
        for phase in PHASES:
            layout.write_bytes(fixture(original, phase))
            for frame, value in FRAMES.items():
                case = phase + "-" + frame
                p = subprocess.run([work / "display.exe", str(value), case], cwd=work, text=True,
                                   capture_output=True, timeout=25, check=False)
                if p.returncode:
                    raise RuntimeError(p.stderr[-3000:])
                line, = [s for s in p.stdout.splitlines() if s.startswith("OBS\t")]
                fields = ("firmware", "mav_type", "frame_class", "frame_type", "page_enabled", "page_visible",
                          "stream_open", "packets_received", "packets_sent")
                result = dict(zip(fields, line.split("\t")[1:], strict=True))
                result["layout_sha256"] = sha(layout.read_bytes())
                for ext in ("png", "tsv"):
                    filename = case + "." + ext
                    data = (work / filename).read_bytes()
                    if ext == "tsv":
                        data = data.replace(b"\r\n", b"\n")
                    if record:
                        (HERE / filename).write_bytes(data)
                    result[ext + "_sha256"] = sha(data)
                observation["cases"][case] = result
        target = HERE / "results.json"
        if record:
            target.write_text(json.dumps(observation, indent=2) + "\n", encoding="utf8")
        else:
            assert observation == json.loads(target.read_text())
        print("Rendered eight disconnected release component cases.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    run(parser.parse_args().record)
