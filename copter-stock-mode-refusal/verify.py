"""Verify the stock mode refusal trace against the relay and TLOG captures."""
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

MODE = mav.MAV_CMD_DO_SET_MODE
WARNING = "Mode change to LOITER failed"


def read(name):
    return (HERE / name).read_bytes()


def parse(data, *, robust=False):
    decoder = mav.MAVLink(None)
    decoder.robust_parsing = robust
    messages = decoder.parse_buffer(data)
    assert messages and decoder.buf_len() == 0
    return messages


def clicks():
    pattern = r"(?m)^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z): click \(\d+,\d+\) label ([\w-]+)$"
    log = read("observation.log").decode()
    return {label: datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
            for stamp, label in re.findall(pattern, log)}


def verify():
    outbound = parse(read("from-stock.bin"))
    commands = [m for m in outbound if m.get_type() == "SET_MODE" or
                (m.get_type() == "COMMAND_LONG" and m.command == MODE)]
    assert [m.get_type() for m in commands] == ["COMMAND_LONG", "SET_MODE", "SET_MODE"]
    command, *legacy = commands
    assert (command.target_system, command.target_component, command.param1, command.param2) == (1, 1, 1, 5)
    assert all((m.target_system, m.base_mode, m.custom_mode) == (1, 1, 5) for m in legacy)
    assert b"".join(m.get_msgbuf() for m in outbound if m not in commands) == read("to-simulator.bin")

    ack_frame = read("failed-ack.bin")
    warning_frame = read("warning.bin")
    ack, warning = parse(ack_frame + warning_frame)
    assert all((m.get_srcSystem(), m.get_srcComponent()) == (1, 1) for m in (ack, warning))
    assert (ack.get_type(), ack.command, ack.result) == ("COMMAND_ACK", MODE, mav.MAV_RESULT_FAILED)
    assert (ack.target_system, ack.target_component) == (command.get_srcSystem(), command.get_srcComponent())
    assert (warning.get_type(), warning.severity, warning.text) == ("STATUSTEXT", mav.MAV_SEVERITY_WARNING, WARNING)
    forwarded = read("to-stock.bin")
    original = read("from-simulator.bin")
    tlog = gzip.decompress(read("vehicle-1.tlog.gz"))
    for payload in (forwarded, tlog):
        assert payload.count(ack_frame) == payload.count(warning_frame) == 1
        assert payload.index(ack_frame) < payload.index(warning_frame)
    assert forwarded.replace(ack_frame, b"", 1).replace(warning_frame, b"", 1) == original

    events = [json.loads(line) for line in read("relay-events.jsonl").splitlines()]
    assert [e["event"] for e in events] == [
        "listening", "connected", "withheld", "withheld", "withheld", "failed-ack", "warning", "disconnected"]
    assert events[0]["interfaces"] == ["lo"] and events[1]["peer"] == "127.0.0.1"
    assert [e["message"] for e in events[2:5]] == ["COMMAND_LONG", "SET_MODE", "SET_MODE"]
    assert events[-1]["withheld"] == 3 and events[-1]["warning"]
    click = clicks()
    ack_time, warning_time = (e["us"] / 1_000_000 for e in events[5:7])
    assert click["failed-ack"] <= ack_time < click["failed-ack"] + 4
    assert click["failed-ack"] + 5 < warning_time <= click["warning"] + 1
    assert click["warning-cleared"] > warning_time + 10

    hearts = [m for m in parse(original, robust=True) if m.get_type() == "HEARTBEAT"
              and (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)]
    assert hearts and all(m.custom_mode == 0 and not (m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED) for m in hearts)
    archive = json.loads(read("archive-comparison.json"))
    assert archive["release_files"] == archive["matching"] == 1317
    assert not archive["missing"] and not archive["changed"]
    hashes = json.loads(read("screen-sha256.json"))
    assert hashes.keys() == {"actions.png", "failed-ack.png", "warning.png", "warning-cleared.png"}
    for name, expected in hashes.items():
        assert hashlib.sha256(read(name)).hexdigest() == expected
    print(f"PASS separate failed ACK and warning, three withheld mode frames, {len(hearts)} disarmed Stabilize heartbeats")


if __name__ == "__main__":
    verify()
