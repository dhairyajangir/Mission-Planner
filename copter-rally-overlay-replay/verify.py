"""Check archived rally reply bytes and the release component's retained marker readbacks."""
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
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

ARCHIVE = ROOT / "sitl-evidence/custom-gcs-fault/fence-rally-bad.tlog"
ARCHIVE_HASH = "23f36022502dc92d4f8c854d6d86251d44eda3f46f2ea34800583a2db23f8279"
RELEASE = ROOT / "mission-planner-portable.zip"
RELEASE_HASH = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"


def first_readback():
    data = ARCHIVE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == ARCHIVE_HASH
    decoder = mav.MAVLink(None)
    offset = 0
    reading = False
    frames = []
    while offset < len(data):
        start = offset + 8
        assert data[start] == 0xfd
        size = 12 + data[start + 1] + (13 if data[start + 2] & 1 else 0)
        offset = start + size
        frame = data[start:offset]
        msg = decoder.decode(bytearray(frame))
        if getattr(msg, "mission_type", None) != 2 or msg.get_type() not in ("MISSION_COUNT", "MISSION_ITEM_INT"):
            continue
        assert (msg.get_srcSystem(), msg.get_srcComponent(), msg.target_system, msg.target_component) == (1, 1, 255, 0)
        if msg.get_type() == "MISSION_COUNT":
            assert not reading and msg.count == 2
            reading = True
        else:
            assert reading and msg.seq == len(frames) and msg.command == 5100 and msg.frame == 3
            frames.append((frame, msg))
            if len(frames) == 2:
                return frames
    raise ValueError("The first rally readback is incomplete")


def replay(frames):
    if os.name != "nt":
        raise SystemExit("Fresh replay requires the Windows .NET Framework compiler.")
    with RELEASE.open("rb") as source:
        digest = hashlib.sha256()
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    assert digest.hexdigest() == RELEASE_HASH
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as directory, ZipFile(RELEASE) as archive:
        work = Path(directory)
        for name in archive.namelist():
            if "/" not in name and (name.lower().endswith(".dll") or name == "MissionPlanner.exe.config"):
                archive.extract(name, work)
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "probe.exe.config")
        for index, (frame, _) in enumerate(frames):
            (work / f"point{index}.bin").write_bytes(frame)
        references = ["MissionPlanner.Maps.dll", "MissionPlanner.Utilities.dll", "MAVLink.dll",
                      "GMap.NET.Core.dll", "GMap.NET.Drawing.dll", "Newtonsoft.Json.dll",
                      "System.Drawing.dll", "System.Windows.Forms.dll",
                      str(compiler.parent / "netstandard.dll")]
        subprocess.run([str(compiler), "/nologo", "/out:probe.exe", *["/r:" + r for r in references],
                        str(HERE / "OverlayReplay.cs")], cwd=work, check=True, timeout=60)
        result = subprocess.run([str(work / "probe.exe")], cwd=work, check=True, capture_output=True,
                                text=True, timeout=60)
    row, = [line[7:] for line in result.stdout.splitlines() if line.startswith("RESULT ")]
    return json.loads(row)


def check(output, frames):
    assert len(output["points"]) == len(output["inputs"]) == len(frames)
    assert len(output["markers"]) == 2 * len(frames)
    for index, (_, msg) in enumerate(frames):
        item = output["inputs"][index]
        point = output["points"][index]
        marker, border = output["markers"][2 * index:2 * index + 2]
        assert item["id"] == msg.command and item["frame"] == msg.frame and item["alt"] == msg.z
        for lat, lng in [(item["lat"], item["lng"]), (point["Lat"], point["Lng"]),
                         (marker["lat"], marker["lng"]), (border["lat"], border["lng"])]:
            assert abs(lat - msg.x / 1e7) < 1e-10 and abs(lng - msg.y / 1e7) < 1e-10
        assert point["Tag"] == marker["tag"] == border["tag"] == str(index + 1)
        assert point["Alt"] == marker["alt"] == 0
        assert marker["type"] == "GMapMarkerRallyPt" and not marker["tooltip"]
        assert border["type"] == "GMapMarkerRect" and border["inner"] == 2 * index


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--fresh", action="store_true", help="repeat the Windows release replay")
    modes.add_argument("--record", action="store_true", help="save a freshly verified Windows result")
    args = parser.parse_args()
    frames = first_readback()
    saved = HERE / "observations.json"
    if args.fresh or args.record:
        result = replay(frames)
        check(result, frames)
        if args.record:
            saved.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n")
        else:
            assert result == json.loads(saved.read_text(encoding="utf8"))
    check(json.loads(saved.read_text(encoding="utf8")), frames)
    print("Two archived rally items, four overlay markers, two matching border links.")
