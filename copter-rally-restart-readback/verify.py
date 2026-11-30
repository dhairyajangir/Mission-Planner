"""Compare the rally restart wire capture and storage with the archived baseline."""
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
RUN = HERE / "run2"
FIELDS = ("seq", "frame", "command", "current", "autocontinue", "param1",
          "param2", "param3", "param4", "x", "y", "z", "mission_type")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frames(path, mavlink, console=()):
    parser = mavlink.MAVLink(None)
    parser.robust_parsing = bool(console)
    messages = parser.parse_buffer(path.read_bytes())
    assert messages and parser.buf_len() == 0
    extras = [msg for msg in messages if msg.get_type() == "BAD_DATA"]
    assert all(msg.reason == "Bad prefix" for msg in extras)
    assert tuple(bytes(msg.data) for msg in extras) == console
    return [msg for msg in messages if msg.get_type() != "BAD_DATA"]


def verify(root):
    evidence = root / "sitl-evidence"
    source = evidence / "archive-fence-rally-rejection"
    sys.path.insert(0, str(evidence / "python"))
    from pymavlink.dialects.v20 import ardupilotmega

    observed = json.loads((RUN / "result.json").read_text())
    previous = json.loads((source / "results.json").read_text())
    assert "error" not in observed and observed["interfaces"] == ["lo"]
    assert observed["binary_sha256"] == previous["binary_sha256"] == digest(evidence / "archive-built/arducopter")
    assert observed["archive_results_sha256"] == digest(source / "results.json")
    archived_digest = digest(source / "eeprom.bin")
    assert observed["archive_eeprom_sha256"] == observed["source_eeprom_sha256_after"] == archived_digest
    assert observed["input_eeprom_sha256"] == archived_digest
    assert observed["post_eeprom_sha256"] == digest(RUN / "eeprom.bin")
    for direction in ("uplink", "downlink"):
        assert observed[direction + "_sha256"] == digest(RUN / (direction + ".bin"))
    up = frames(RUN / "uplink.bin", ardupilotmega)
    startup = (b"\n\nInit ArduCopter V4.8.0-dev (72b23820)\n\nFree RAM: 524288\n"
               b"Booting 0/0\n0 0 0 AP_Logger_File: buffer size=204800\n")
    down = frames(RUN / "downlink.bin", ardupilotmega, (startup, b"Init Gyro", b"*"))
    assert [msg.get_type() for msg in up] == [
        "HEARTBEAT", "MISSION_REQUEST_LIST", "MISSION_REQUEST_INT", "MISSION_REQUEST_INT", "MISSION_ACK",
    ]
    assert all((msg.get_srcSystem(), msg.get_srcComponent()) == (255, 190) for msg in up)
    assert all((msg.target_system, msg.target_component, msg.mission_type) == (1, 1, 2) for msg in up[1:])
    assert [msg.seq for msg in up[2:4]] == [0, 1] and up[-1].type == 0
    hb = [msg for msg in down if msg.get_type() == "HEARTBEAT"]
    assert len(hb) >= 2 and all(msg.type == 2 and msg.autopilot == 3 and not msg.base_mode & 128 for msg in hb)
    counts = [msg for msg in down if msg.get_type() == "MISSION_COUNT"]
    assert [msg.to_dict() for msg in counts] == [observed["count"]]
    assert (counts[0].count, counts[0].mission_type, counts[0].target_system, counts[0].target_component) == (2, 2, 255, 190)
    items = [msg for msg in down if msg.get_type() == "MISSION_ITEM_INT"]
    new_rows = [{key: getattr(msg, key) for key in FIELDS} for msg in items]
    assert new_rows == observed["items"] and len(items) == 2
    assert all((msg.get_srcSystem(), msg.get_srcComponent(), msg.mission_type) == (1, 1, 2) for msg in items)
    old_rows = previous["checks"]["rally_rejection"]["readback"]
    for old, new in zip(old_rows, new_rows):
        assert [old[k] for k in ("seq", "lat", "lon", "alt", "command", "param1")] == [
            new[k] for k in ("seq", "x", "y", "z", "command", "param1")
        ]
    before = (source / "eeprom.bin").read_bytes()
    after = (RUN / "eeprom.bin").read_bytes()
    assert len(before) == len(after) == 16384
    for offset, size in ((3786, 150), (3958, 90), (5376, 300), (9472, 300)):
        assert before[offset:offset + size] == after[offset:offset + size]
    for slot, row in enumerate(new_rows):
        assert struct.unpack_from("<iih", before, 3958 + 15 * slot) == (row["x"], row["y"], row["z"])
    assert json.loads((HERE / "run1/result.json").read_text())["items"] == new_rows


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent)
    print("PASS Copter rally restart wire readback, disarm state, and persisted storage")
