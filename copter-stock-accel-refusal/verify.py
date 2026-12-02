"""Check that the stock calibration prompt followed a simulated refusal."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav


def parse(data, *, robust=False):
    decoder = mav.MAVLink(None)
    decoder.robust_parsing = robust
    messages = decoder.parse_buffer(data)
    assert messages and decoder.buf_len() == 0
    return messages


def verify():
    read = lambda name: (HERE / name).read_bytes()
    up, forward_up = read("from-stock.bin"), read("to-simulator.bin")
    down, forward_down = read("from-simulator.bin"), read("to-stock.bin")
    outgoing = parse(up)
    launches = [m for m in outgoing if m.get_type() == "COMMAND_LONG" and m.command == mav.MAV_CMD_PREFLIGHT_CALIBRATION]
    assert len(launches) == 1
    launch = launches[0]
    assert (launch.get_srcSystem(), launch.get_srcComponent(), launch.target_system, launch.target_component) == (255, 190, 1, 1)
    assert [getattr(launch, f"param{i}") for i in range(1, 8)] == [0, 0, 0, 0, 1, 0, 0]
    frame = bytes(launch.get_msgbuf())
    assert up.count(frame) == 1 and up.replace(frame, b"", 1) == forward_up
    assert not any(m.get_type() == "PARAM_SET" or
                   (m.get_type() == "COMMAND_LONG" and m.command == mav.MAV_CMD_ACCELCAL_VEHICLE_POS)
                   for m in outgoing)

    # The original simulator stream contains a non-MAVLink startup prefix.
    received = parse(forward_down, robust=True)
    replies = [m for m in received if m.get_type() == "COMMAND_ACK" and m.command == launch.command]
    assert len(replies) == 1
    refusal = replies[0]
    assert (refusal.get_srcSystem(), refusal.get_srcComponent(), refusal.target_system, refusal.target_component) == (1, 1, 255, 190)
    assert refusal.result == mav.MAV_RESULT_DENIED
    frame = bytes(refusal.get_msgbuf())
    assert forward_down.count(frame) == 1 and forward_down.replace(frame, b"", 1) == down
    assert gzip.decompress(read("vehicle-1.tlog.gz")).count(frame) == 1
    heartbeats = [m for m in received if m.get_type() == "HEARTBEAT" and m.get_srcSystem() == 1]
    assert heartbeats and all(not (m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED) for m in heartbeats)

    events = [json.loads(line) for line in (HERE / "relay-events.jsonl").read_text().splitlines()]
    assert [e["event"] for e in events] == ["listening", "accepted", "refused-calibration", "disconnected"]
    assert events[0]["interfaces"] == ["lo"] and events[1]["peer"] == "127.0.0.1"
    assert (events[2]["command"], events[2]["result"]) == (launch.command, refusal.result)
    assert "Open MissionPlanner.GCSViews.ConfigurationView.ConfigAccelerometerCalibration Accel Calibration" in (HERE / "release.log").read_text(encoding="utf-8", errors="replace")
    hashes = {
        "accel-idle.png": "9dde4396d46bbcfd1d497135b23107ec142090c67bb433b91ca5331512a0546d",
        "refusal.png": "cea6e76ee4b8423798932c771be65c9161d33daf3ead74c8a12000346ff2d809",
    }
    for name, expected in hashes.items():
        assert hashlib.sha256(read(name)).hexdigest() == expected
    archive = json.loads(read("archive-comparison.json"))
    assert archive["release_files"] == archive["matching"] == 1317
    assert not archive["missing"] and not archive["changed"]
    print(f"PASS stock Copter calibration refusal capture ({len(heartbeats)} disarmed vehicle heartbeats)")


if __name__ == "__main__":
    verify()
