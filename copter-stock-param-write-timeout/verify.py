"""Verify the stock write timeout and independent capacity read."""
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav
from pymavlink.mavftp import MAVFTP

PARAMETER = "BATT_CAPACITY"


def read(name):
    return (HERE / name).read_bytes()


def packets(data, robust=False):
    parser = mav.MAVLink(None)
    parser.robust_parsing = robust
    messages = parser.parse_buffer(data)
    assert messages and (robust or parser.buf_len() == 0)
    return messages


def packed_values(messages):
    completed = []
    data = bytearray()
    for message in messages:
        if message.get_type() != "FILE_TRANSFER_PROTOCOL" or message.get_srcSystem() != 1:
            continue
        payload = bytes(message.payload)
        _, _, op, size, request, _, _, offset = struct.unpack_from("<HBBBBBBI", payload)
        if (op, request) == (128, 15):
            assert offset == len(data)
            data.extend(payload[12:12 + size])
        if (op, request) == (129, 15):
            assert payload[12] == 6 and offset == len(data)
            decoded = MAVFTP.ftp_param_decode(bytes(data))
            assert len(decoded.params) == 1431
            completed.append((len(data), next(row[1] for row in decoded.params if row[0] == PARAMETER.encode("ascii"))))
            data.clear()
    assert not data
    return completed


def verify():
    out = packets(read("from-stock.bin"))
    writes = [m for m in out if m.get_type() == "PARAM_SET"]
    assert len(writes) == 4
    assert all((m.param_id, m.param_value, m.target_system, m.target_component) == (PARAMETER, 3400, 1, 1)
               and (m.get_srcSystem(), m.get_srcComponent()) == (255, 190) for m in writes)
    assert all(m.get_type() != "PARAM_EXT_SET" for m in out)
    storage = [m for m in out if m.get_type() == "COMMAND_LONG" and m.command == mav.MAV_CMD_PREFLIGHT_STORAGE]
    assert not storage
    assert b"".join(m.get_msgbuf() for m in out if m not in writes) == read("to-simulator.bin")
    assert read("from-simulator.bin") == read("to-stock.bin")
    telemetry = gzip.decompress(read("vehicle-1.tlog.gz"))
    assert all(telemetry.count(bytes(m.get_msgbuf())) == 1 for m in writes)

    received = packets(read("to-stock.bin"), robust=True)
    assert not any(m.get_type() == "PARAM_VALUE" and m.param_id == PARAMETER and m.param_value == 3400
                   for m in received)
    assert packed_values(received) == [(15972, 3300), (15982, 3300)]

    hearts = [m for m in received if m.get_type() == "HEARTBEAT" and m.get_srcSystem() == 1]
    assert hearts and all(not (m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED) for m in hearts)
    independent = packets(read("independent.bin"), robust=True)
    values = [m.param_value for m in independent if m.get_type() == "PARAM_VALUE"
              and m.get_srcSystem() == 1 and m.param_id == PARAMETER]
    assert values == [3300]
    request, = packets(read("request-capacity.bin"))
    assert (request.get_type(), request.param_id, request.param_index, request.target_system,
            request.target_component) == ("PARAM_REQUEST_READ", PARAMETER, -1, 1, 1)

    events = [json.loads(line) for line in read("relay-events.jsonl").splitlines()]
    assert [e["event"] for e in events] == ["listening", "connected", *(["withheld"] * 4), "disconnected"]
    assert events[0]["interfaces"] == ["lo"] and events[1]["peer"] == "127.0.0.1"
    assert [e["attempt"] for e in events[2:6]] == [1, 2, 3, 4]
    observation = read("observation.log").decode()
    action = r"(?m)^(\S+Z): click \(\d+,\d+\) label ([\w-]+)$"
    times = {label: datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
             for stamp, label in re.findall(action, observation)}
    assert times["no-reply"] <= events[2]["us"] / 1_000_000 <= events[5]["us"] / 1_000_000 < times["save-summary"]
    assert times["save-summary"] < times["independent"] < times["refreshed"] < times["disconnect"]
    assert b"Set BATT_CAPACITY Failed" in read("windows-no-reply.txt")
    assert b"Not all parameters successfully saved." in read("windows-save-summary.txt")
    archive = json.loads(read("archive-comparison.json"))
    assert archive["release_files"] == archive["matching"] == 1317
    assert not archive["missing"] and not archive["changed"]
    hashes = json.loads(read("screen-sha256.json"))
    assert hashes.keys() == {"search.png", "confirm.png", "no-reply.png", "save-summary.png",
                             "still-edited.png", "refreshed.png"}
    for name, expected in hashes.items():
        assert hashlib.sha256(read(name)).hexdigest() == expected
    span = (events[5]["us"] - events[2]["us"]) / 1_000_000
    print(f"PASS four withheld writes over {span:.3f}s; independent capacity 3300; {len(hearts)} disarmed heartbeats")


if __name__ == "__main__":
    verify()
