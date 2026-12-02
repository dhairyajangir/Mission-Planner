"""Verify the stock fence rejection and unchanged simulator readback."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

FENCE = mav.MAV_MISSION_TYPE_FENCE
FIELDS = ("seq", "command", "param1", "param2", "param3", "param4", "x", "y", "z",
          "frame", "current", "autocontinue", "mission_type")
BLOCKED = {"MISSION_COUNT", "MISSION_ITEM_INT", "MISSION_ITEM", "MISSION_CLEAR_ALL",
           "MISSION_WRITE_PARTIAL_LIST", "MISSION_SET_CURRENT", "FENCE_POINT", "PARAM_SET", "SET_MODE"}


def read(name):
    return (HERE / name).read_bytes()


def frames(data, robust=False):
    parser = mav.MAVLink(None)
    parser.robust_parsing = robust
    messages = parser.parse_buffer(data)
    assert messages
    if not robust:
        assert parser.buf_len() == 0
    return messages


def fence_items(messages, target):
    return [m for m in messages if m.get_type() == "MISSION_ITEM_INT"
            and (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)
            and (m.target_system, m.target_component) == target and m.mission_type == FENCE]


def fields(messages):
    return [tuple(getattr(m, key) for key in FIELDS) for m in messages]


def verify():
    out = frames(read("from-stock.bin"))
    blocked = [m for m in out if m.get_type() in BLOCKED]
    assert blocked[0].get_type() == "MISSION_COUNT" and blocked[0].count == 4
    assert all(m.get_type() == "MISSION_ITEM_INT" for m in blocked[1:])
    assert all((m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component, m.mission_type)
               == (255, 190, 1, 1, FENCE) for m in blocked)
    items = {}
    for m in blocked[1:]:
        assert items.setdefault(m.seq, m.to_dict()) == m.to_dict()
    assert list(items) == [0, 1, 2, 3]
    assert [item["command"] for item in items.values()] == [5001, 5001, 5001, 5004]
    assert [item["param1"] for item in items.values()] == [3, 3, 3, 35]
    assert b"".join(m.get_msgbuf() for m in out if m not in blocked) == read("to-simulator.bin")

    incoming = read("from-simulator.bin")
    forwarded = read("to-stock.bin")
    telemetry = gzip.decompress(read("vehicle-1.tlog.gz"))
    replies = frames(read("replies.bin"))
    assert [m.get_type() for m in replies] == ["MISSION_REQUEST_INT"] + ["MISSION_REQUEST"] * 3 + ["MISSION_ACK"]
    assert [m.seq for m in replies[:-1]] == [0, 1, 2, 3]
    assert replies[-1].type == mav.MAV_MISSION_DENIED
    assert all((m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component, m.mission_type)
               == (1, 1, 255, 190, FENCE) for m in replies)
    cursor = 0
    for m in replies:
        frame = bytes(m.get_msgbuf())
        assert forwarded.count(frame) == telemetry.count(frame) == 1
        at = forwarded.index(frame, cursor)
        forwarded = forwarded[:at] + forwarded[at + len(frame):]
        cursor = at
    assert forwarded == incoming
    real = frames(incoming, robust=True)
    before = fence_items(real, (255, 190))
    afterwards = fence_items(frames(read("independent.bin"), robust=True), (252, 191))
    assert [m.seq for m in before] == [0, 1, 2, 3]
    assert fields(before) == fields(afterwards)
    assert before[-1].command == 5004 and before[-1].param1 == 25
    hearts = [m for m in real if m.get_type() == "HEARTBEAT" and m.get_srcSystem() == 1]
    assert hearts and all(not (m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED) for m in hearts)
    events = [json.loads(line) for line in read("relay-events.jsonl").splitlines()]
    assert events[0]["interfaces"] == ["lo"] and events[1]["peer"] == "127.0.0.1"
    assert [e["seq"] for e in events if e["event"] == "withheld-item"] == [0, 1, 2, 3]
    assert [e["result"] for e in events if e["event"] == "denied"] == [mav.MAV_MISSION_DENIED]
    assert events[-1]["event"] == "disconnected" and events[-1]["items"] == 4
    assert b"MAV_MISSION_DENIED" in read("release.log")
    assert b"Upload FENCE failed FENCE_CIRCLE_EXCLUSION MAV_MISSION_DENIED" in read("windows-denied.txt")
    archive = json.loads(read("archive-comparison.json"))
    assert archive["release_files"] == archive["matching"] == 1317
    assert not archive["missing"] and not archive["changed"]
    hashes = json.loads(read("screen-sha256.json"))
    assert hashes.keys() == {"fence-grid.png", "edited-radius.png", "denied.png", "independent.png"}
    for name, expected in hashes.items():
        assert hashlib.sha256(read(name)).hexdigest() == expected
    print(f"PASS upload of 35 m denied, independent read still 25 m, {len(hearts)} disarmed heartbeats")


def verify_int_timeout():
    run = HERE / "run3-int-request-timeout"
    outbound = frames((run / "from-stock.bin").read_bytes())
    withheld = [m for m in outbound if m.get_type() in BLOCKED]
    assert withheld[0].get_type() == "MISSION_COUNT" and withheld[0].count == 4
    retries = withheld[1:]
    assert len(retries) > 1 and all(m.get_type() == "MISSION_ITEM_INT" and m.seq == 0 for m in retries)
    assert b"".join(m.get_msgbuf() for m in outbound if m not in withheld) == (run / "to-simulator.bin").read_bytes()
    replies = frames((run / "replies.bin").read_bytes())
    assert [(m.get_type(), m.seq) for m in replies] == [("MISSION_REQUEST_INT", 0), ("MISSION_REQUEST_INT", 1)]
    tlog = gzip.decompress((run / "vehicle-1.tlog.gz").read_bytes())
    assert all(bytes(m.get_msgbuf()) in tlog for m in replies)
    timeout = b"Timeout on read - setWP"
    assert timeout in (run / "release.log").read_bytes()
    assert timeout in (run / "windows-timeout.txt").read_bytes()
    print(f"PASS INT next-item case timed out after {len(retries)} item-zero sends")


if __name__ == "__main__":
    verify()
    verify_int_timeout()
