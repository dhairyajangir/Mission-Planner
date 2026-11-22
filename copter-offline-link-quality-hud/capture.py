"""Read three local disarmed heartbeats with the released library and render the HUD."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RELEASE_FILES = ("MissionPlanner.ArduPilot.dll", "MissionPlanner.Controls.dll", "MissionPlanner.Utilities.dll",
                 "MAVLink.dll", "MissionPlanner.exe.config")


def fixture():
    sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega as mav
    sender = mav.MAVLink(None, srcSystem=1, srcComponent=1)
    records = bytearray()
    for seq in range(1, 4):
        sender.seq = seq
        heartbeat = mav.MAVLink_heartbeat_message(mav.MAV_TYPE_QUADROTOR, mav.MAV_AUTOPILOT_ARDUPILOTMEGA,
                                                   0, 0, mav.MAV_STATE_STANDBY, 3)
        records.extend((1700000000000000 + seq * 1000000).to_bytes(8, "big"))
        records.extend(heartbeat.pack(sender))
    return bytes(records)


def capture(output):
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory(prefix="mp-offline-quality-") as temp:
        work = Path(temp)
        saved = work / "evidence"
        saved.mkdir()
        (saved / "heartbeat.tlog").write_bytes(fixture())
        with ZipFile(ROOT / "mission-planner-portable.zip") as archive:
            for name in archive.namelist():
                if "/" not in name and name.lower().endswith((".dll", ".dll.config", "missionplanner.exe.config")):
                    with archive.open(name) as source, (work / name).open("wb") as dest:
                        shutil.copyfileobj(source, dest)
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "probe.exe.config")
        subprocess.run([compiler, "/nologo", "/out:probe.exe", "/r:Microsoft.CSharp.dll",
                        "/r:System.Drawing.dll", HERE / "LinkQuality.cs"], cwd=work, check=True)
        subprocess.run([work / "probe.exe", saved], cwd=work, check=True, timeout=85)
        hashes = {name: hashlib.sha256((work / name).read_bytes()).hexdigest() for name in RELEASE_FILES}
        (saved / "release.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
        shutil.copytree(saved, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the observations")
    capture(parser.parse_args().output.resolve())
