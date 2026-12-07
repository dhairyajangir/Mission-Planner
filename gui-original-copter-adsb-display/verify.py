"""Replay the isolated original release's ADSB rendering observation (requires Pillow)."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mavlink

PANE = (260, 152, 1180, 670)
BLANK = (38, 39, 40)


def records(tlog):
    decoder = mavlink.MAVLink(None)
    pos = 0
    while pos < len(tlog):
        start = pos + 8  # Mission Planner prefixes each wire frame with a timestamp.
        if start + 3 > len(tlog) or tlog[start] not in (0xFE, 0xFD):
            raise ValueError(f"Invalid tlog record at {pos}")
        header = 10 if tlog[start] == 0xFD else 6
        signature = 13 if header == 10 and tlog[start + 2] & 1 else 0
        body = start + header
        body_end = body + tlog[start + 1]
        end = body_end + 2 + signature
        if end > len(tlog):
            raise ValueError(f"Truncated wire frame at {pos}")
        msg = decoder.decode(bytearray(tlog[start:end]))
        if msg.get_msgId() not in mavlink.mavlink_map:
            raise ValueError(f"Unverified message at {pos}")
        yield (int.from_bytes(tlog[pos:start], "big"), msg.get_srcSystem(), msg.get_srcComponent(),
               msg.get_msgId(), tlog[body:body_end])
        pos = end


def adsb_count(packets):
    return sum(kind == 246 for _, _, _, kind, _ in packets)


def verify():
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["release_files"] == archive["matching"] == 1317 and not archive["missing"] and not archive["changed"]
    obs = (HERE / "observation.log").read_text()
    network_table = obs.split("total 0", 1)[0]
    assert re.findall(r"^\s*(\w+):\s+\d+", network_table, re.M) == ["lo"]
    assert "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a  MissionPlanner.exe" in obs
    assert re.findall(r"click \(\d+,\d+\) (.+)", obs) == ["SETUP", "Mandatory Hardware", "ADSB"]
    log = (HERE / "release.log").read_text(errors="replace")
    assert "TotalReceived 1431 TotalReported 1431" in log
    activation = log.split("Open MissionPlanner.GCSViews.ConfigurationView.ConfigADSB ADSB", 1)[1]
    for cue in ("add ctl ADSB_TYPE ", "add ctl AVD_ENABLE ", "Activate Done "):
        assert cue in activation
    states = (HERE / "visibility.txt").read_text()
    for name in ("Flight Identification:", "Aircraft Registration"):
        block = states.split('"' + name + '"', 1)[1].split("-geometry", 1)[0]
        assert "Map State: IsViewable" in block
    colors = {}
    for label in ("mandatory", "adsb", "resized"):
        with Image.open(HERE / f"{label}.png") as img:
            assert img.size == (1280, 800)
            counts = img.convert("RGB").crop(PANE).getcolors(476560)
        colors[label] = len(counts)
        if label != "mandatory":
            assert counts == [(476560, BLANK)]
            tree = (HERE / f"windows-{label}.txt").read_text()
            geometry = "1101x577" if label == "adsb" else "1150x610"
            assert re.search(r'Mission Planner 1\.3\.83.*ArduCopter[^\n]*' + geometry, tree)
            for name in ("ADSB Type (ADSB_TYPE)", "Enable Avoidance using ADSB (AVD_ENABLE)"):
                assert name in tree
    assert colors["mandatory"] == 198
    assert hashlib.sha256((HERE / "adsb.png").read_bytes()).hexdigest() == "48f23889f709cdea9eb07346b42cb489060e4197ed873f733e62db7049d6312e"
    assert (HERE / "adsb.png").read_bytes() == (HERE / "resized.png").read_bytes()
    baseline = runpy.run_path(str(HERE.parent / "gui-original-copter-sensor-options/verify.py"))
    telemetry = gzip.decompress((HERE / "vehicle.tlog.gz").read_bytes())
    packets = list(records(telemetry))
    assert len(telemetry) == 293119 and len(packets) == 6461
    assert len({packet[3] for packet in packets}) == 40
    # Pinned release ExtLibs/Mavlink/Mavlink.cs defines ID 246 with CRC extra 184.
    report = mavlink.MAVLink_adsb_vehicle_message(0, 0, 0, 0, 0, 0, 0, 0, b"TEST", 0, 0, 0, 0)
    assert (report.get_msgId(), report.crc_extra) == (246, 184)
    control = telemetry[:8] + report.pack(mavlink.MAVLink(None))
    positive, = records(control)
    assert adsb_count([positive]) == 1
    packed = baseline["sensor_snapshot"](iter(packets))
    assert packed["all_parameter_count"] == 1431 and packed["sensor_values"]["ADSB_TYPE"] == 0
    heartbeats = [body for _, sid, cid, kind, body in packets if (sid, cid, kind) == (1, 1, 0)]
    assert len(heartbeats) == 77 and all(not (body[6] & 128) for body in heartbeats)
    writes = sum(sid == 255 and kind == 23 for _, sid, _, kind, _ in packets)
    reports = adsb_count(packets)
    assert writes == 0 and reports == 0
    return {"release_members_matched": 1317, "pane_colors": colors, "pane_pixels": 476560,
            "disarmed_heartbeats": len(heartbeats), "parameter_count": 1431, "ADSB_TYPE": 0,
            "PARAM_SET_requests": writes, "ADSB_VEHICLE_reports": reports,
            "decoded_tlog_records": len(packets), "distinct_message_ids": len({p[3] for p in packets}),
            "positive_control_ADSB_VEHICLE_reports": adsb_count([positive])}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
