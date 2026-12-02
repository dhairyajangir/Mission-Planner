"""Check the stock HUD screenshots against both independent GPS packet streams."""
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FILES = {
    "baseline.png": "91c177c940688172a1ba6983c3f2f0fe975743418171ac26c9e248be6821c7f7",
    "loss.png": "49410ff6b84a41c5a12da968339029102a826176a148ed968ad6809416ada432",
    "recovery.png": "b258b1defe1f6874f4b34e7945e40cded6775003cb46eea34b133c1296a3534f",
    "vehicle-1.tlog.gz": "44d4de7a7b09a0e91e5d00f21f19cd850822b0342dfe127555473e63a979d295",
    "gps-controller-up.bin": "4e063f68f124da2ec73f5e50b985878e3ba1cc7d8a82338f1ea507f01935be11",
    "gps-controller-down.bin": "0fc5881609d53db341cdda131918374eb9e2d62bd7c103c85286b266b9e90ae6",
}


def parse_serial(name, codec):
    parser = codec.MAVLink(None)
    frames = parser.parse_buffer((HERE / name).read_bytes())
    assert frames and parser.buf_len() == 0
    return frames


def verify():
    sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega as codec

    for name, digest in FILES.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
    observation = (HERE / "observation.log").read_text()
    assert "646e5b5a2d294a200dfeee25558963ca50141b6dc5c08c1dd6880607e0c35a57  /sim/arducopter" in observation
    assert "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a  MissionPlanner.exe" in observation
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317
    assert archive["changed"] == archive["missing"] == []

    events = [json.loads(line) for line in (HERE / "gps-controller.jsonl").read_text().splitlines()]
    assert [event["event"] for event in events] == [
        "network", "original-value", "baseline", "gps-disabled", "loss", "gps-enabled", "recovery",
        "finished-disarmed",
    ]
    assert events[0]["interfaces"] == ["lo"]
    assert [events[i]["value"] for i in (1, 3, 5)] == [1, 0, 1]
    assert 3_500_000 < events[6]["us"] - events[4]["us"] < 4_500_000
    uplink = parse_serial("gps-controller-up.bin", codec)
    assert [m.get_type() for m in uplink] == [
        "HEARTBEAT", "REQUEST_DATA_STREAM", "PARAM_REQUEST_READ", "PARAM_SET", "PARAM_SET",
    ]
    assert all((m.get_srcSystem(), m.get_srcComponent()) == (253, 190) for m in uplink)
    assert all((m.target_system, m.target_component, m.param_id) == (1, 1, "SIM_GPS1_ENABLE") for m in uplink[2:])
    assert [m.param_value for m in uplink[3:]] == [0, 1]
    downlink = parse_serial("gps-controller-down.bin", codec)
    echoes = [m for m in downlink if m.get_type() == "PARAM_VALUE" and m.param_id == "SIM_GPS1_ENABLE"]
    assert all((m.get_srcSystem(), m.get_srcComponent(), m.param_index) == (1, 1, 65535) for m in echoes)
    assert [m.param_value for m in echoes] == [1, 0, 1]
    gps_secondary = {(m.time_usec, m.fix_type, m.satellites_visible) for m in downlink
                     if m.get_type() == "GPS_RAW_INT" and m.get_srcSystem() == 1}

    decoder = ROOT / "copter-rally-restart-readback"
    sys.path.insert(0, str(decoder))
    try:
        read_tlog = runpy.run_path(str(decoder / "verify_plan.py"))["tlog_records"]
    finally:
        sys.path.pop(0)
    data = gzip.decompress((HERE / "vehicle-1.tlog.gz").read_bytes())
    records = list(read_tlog(data, codec))
    assert len(records) == 6383
    assert not any(m.get_srcSystem() == 255 and m.get_type() in {"PARAM_SET", "PARAM_EXT_SET", "SET_MODE"}
                   for _, m in records)
    commands = {m.command for _, m in records if m.get_srcSystem() == 255 and m.get_type() in {"COMMAND_LONG", "COMMAND_INT"}}
    assert commands == {511, 512, 520, 42428}
    heart = [m for _, m in records if m.get_srcSystem() == 1 and m.get_type() == "HEARTBEAT"]
    assert len(heart) == 75 and all(not m.base_mode & 128 and m.custom_mode == 0 for m in heart)
    gps = [(t, m.fix_type, m.satellites_visible) for t, m in records
           if m.get_srcSystem() == 1 and m.get_type() == "GPS_RAW_INT"]
    frames = [(int(time), label) for time, label in (line.split() for line in (HERE / "frame-times.txt").read_text().splitlines())]
    assert [label for _, label in frames] == ["baseline", "loss", "recovery"]
    for (stamp, _), event, expected in zip(frames, (events[2], events[4], events[6]), ((6, 10), (1, 3), (6, 10))):
        assert event["us"] < stamp and (event["fix_type"], event["satellites"]) == expected
        assert (event["time_usec"], *expected) in gps_secondary
        before = max(point for point in gps if point[0] <= stamp)
        after = min(point for point in gps if point[0] >= stamp)
        assert before[1:] == after[1:] == expected
        assert 0 <= stamp - before[0] < 500_000 and 0 <= after[0] - stamp < 600_000


if __name__ == "__main__":
    verify()
    print("PASS live stock Copter HUD GPS loss and restoration with timestamped wire comparison")
