"""Read release metadata. No application or flight-log playback is started."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
METHODS = {
    "MissionPlanner.exe": [
        "MissionPlanner.GCSViews.FlightData/BUT_loadtelem_Click",
        "MissionPlanner.GCSViews.FlightData/LoadLogFile",
        "MissionPlanner.GCSViews.InitialSetup/get_isConnected",
        "MissionPlanner.GCSViews.InitialSetup/get_isCopter",
        "MissionPlanner.GCSViews.InitialSetup/get_isCopter35plus",
        "MissionPlanner.GCSViews.InitialSetup/get_gotAllParams",
    ],
    "MissionPlanner.ArduPilot.dll": [
        "MissionPlanner.MAVLinkInterface/set_logreadmode",
        "MissionPlanner.MAVLinkInterface/set_logplaybackfile",
    ],
}


def read():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as directory, ZipFile(ROOT / "mission-planner-portable.zip") as archive:
        work = Path(directory)
        shutil.copyfile(ROOT / "research-tools/Mono.Cecil.dll", work / "Mono.Cecil.dll")
        subprocess.run([compiler, "/nologo", "/r:Mono.Cecil.dll", "/out:read.exe", HERE / "PlaybackIL.cs"],
                       cwd=work, check=True)
        sections = []
        for name, methods in METHODS.items():
            payload = archive.read(name)
            (work / name).write_bytes(payload)
            sections.append(name + " SHA256 " + hashlib.sha256(payload).hexdigest() + "\n")
            sections.append(subprocess.check_output([work / "read.exe", name, *methods], cwd=work, text=True))
        return "".join(sections)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    result = read()
    path = HERE / "playback-il.txt"
    if parser.parse_args().record:
        path.write_text(result, encoding="utf8", newline="\n")
    assert path.read_text(encoding="utf8") == result
    print("Matched both stock assemblies and eight compiled method bodies.")
