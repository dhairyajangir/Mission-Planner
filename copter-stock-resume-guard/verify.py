"""Verify the stock Resume Mission Cancel and synthetic rejection paths."""
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

MUTATIONS = {"MISSION_COUNT", "MISSION_ITEM", "MISSION_ITEM_INT", "MISSION_CLEAR_ALL",
             "MISSION_SET_CURRENT", "MISSION_WRITE_PARTIAL_LIST", "SET_MODE", "PARAM_SET", "PARAM_EXT_SET"}
TRANSFER = MUTATIONS | {"MISSION_ACK", "MISSION_REQUEST", "MISSION_REQUEST_INT", "MISSION_REQUEST_LIST"}


def read(name):
    return (HERE / name).read_bytes()


def packets(data):
    decoder = mav.MAVLink(None)
    messages = decoder.parse_buffer(data)
    assert messages and decoder.buf_len() == 0
    return messages


def verify():
    observer = ROOT / "copter-rally-restart-readback"
    sys.path.insert(0, str(observer))
    try:
        tlog_records = runpy.run_path(str(observer / "verify_plan.py"))["tlog_records"]
    finally:
        sys.path.pop(0)
    tlog = gzip.decompress(read("vehicle-1.tlog.gz"))
    records = list(tlog_records(tlog, mav))
    actions = re.findall(r"(?m)^(\S+Z): click \(\d+,\d+\) label ([\w-]+)$", read("observation.log").decode())
    time = {label: int(datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp() * 1_000_000)
            for stamp, label in actions}
    assert time["resume-warning"] < time["resume-at"] < time["cancelled"] < time["rewrite-denied"]
    mission = [(stamp, m) for stamp, m in records if m.get_type() in TRANSFER and
               getattr(m, "mission_type", -1) == mav.MAV_MISSION_TYPE_MISSION]
    assert all(stamp >= time["rewrite-denied"] for stamp, _ in mission)
    sequence = [(m.get_srcSystem(), m.get_type()) for _, m in mission]
    assert sequence == [
        (255, "MISSION_REQUEST_INT"), (1, "MISSION_ITEM_INT"),
        (255, "MISSION_REQUEST_LIST"), (1, "MISSION_COUNT"),
        (255, "MISSION_REQUEST_INT"), (1, "MISSION_ITEM_INT"),
        (255, "MISSION_REQUEST_INT"), (1, "MISSION_ITEM_INT"),
        (255, "MISSION_COUNT"), (1, "MISSION_REQUEST"),
        (255, "MISSION_ITEM"), (1, "MISSION_ACK"),
    ]
    messages = [m for _, m in mission]
    assert [messages[i].seq for i in (0, 1, 4, 5, 6, 7, 9, 10)] == [1, 1, 0, 0, 1, 1, 0, 0]
    assert messages[3].count == messages[8].count == 2
    assert messages[10].command == mav.MAV_CMD_NAV_WAYPOINT
    assert messages[-1].type == mav.MAV_MISSION_DENIED

    uplink = packets(read("from-stock.bin"))
    blocked = [m for m in uplink if m.get_type() in MUTATIONS]
    assert [m.get_type() for m in blocked] == ["MISSION_COUNT", "MISSION_ITEM"]
    assert [bytes(m.get_msgbuf()) for m in blocked] == [bytes(messages[i].get_msgbuf()) for i in (8, 10)]
    assert all(m.command in {511, 512, 520, 42428} for m in uplink if m.get_type() in {"COMMAND_LONG", "COMMAND_INT"})
    assert b"".join(m.get_msgbuf() for m in uplink if m not in blocked) == read("to-simulator.bin")
    replies = [bytes(m.get_msgbuf()) for m in packets(read("replies.bin"))]
    assert replies == [bytes(messages[i].get_msgbuf()) for i in (9, 11)]
    downlink = read("to-stock.bin")
    for frame in replies:
        assert downlink.count(frame) == 1
        downlink = downlink.replace(frame, b"", 1)
    assert downlink == read("from-simulator.bin")

    events = [json.loads(line) for line in read("relay-events.jsonl").splitlines()]
    assert [e["event"] for e in events] == [
        "listening", "connected", "withheld-count", "requested-first", "withheld-first-item", "denied", "disconnected"]
    assert events[0]["interfaces"] == ["lo"] and events[1]["peer"] == "127.0.0.1"
    assert events[2]["us"] >= time["rewrite-denied"] and events[-1]["stage"] == 2
    assert b"Warning this will reprogram your mission" in read("windows-resume-warning.txt")
    assert b'"1":' in read("windows-resume-at.txt") and b'"Cancel":' in read("windows-resume-at.txt")
    assert b"Upload wps failed WAYPOINT MAV_MISSION_DENIED" in read("windows-rewrite-denied.txt")
    hearts = [m for _, m in records if m.get_type() == "HEARTBEAT" and (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)]
    assert hearts and all(m.custom_mode == 0 and not (m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED) for m in hearts)
    archive = json.loads(read("archive-comparison.json"))
    assert archive["release_files"] == archive["matching"] == 1317
    assert not archive["missing"] and not archive["changed"]
    hashes = json.loads(read("screen-sha256.json"))
    assert hashes.keys() == {"resume-warning.png", "resume-at.png", "cancelled.png",
                             "rewrite-denied.png", "after-denial.png"}
    for name, expected in hashes.items():
        assert hashlib.sha256(read(name)).hexdigest() == expected
    print(f"PASS stock resume cancellation and denied rewrite; {len(hearts)} disarmed Stabilize heartbeats")


if __name__ == "__main__":
    verify()
