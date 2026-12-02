"""Compare the stock PLAN read with a separate typed fence client."""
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

FIELDS = ("seq", "command", "param1", "param2", "param3", "param4", "x", "y", "z",
          "frame", "current", "autocontinue", "mission_type")


def read(name):
    return (HERE / name).read_bytes()


def tlog(data):
    decoder = mav.MAVLink(None)
    offset = 0
    while offset < len(data):
        stamp = struct.unpack_from(">Q", data, offset)[0]
        start = offset + 8
        version, payload, flags = data[start:start + 3]
        overhead = {254: 8, 253: 12 + (13 if flags & 1 else 0)}
        end = start + overhead[version] + payload
        assert end <= len(data)
        yield stamp, decoder.decode(bytearray(data[start:end]))
        offset = end


def fields(rows):
    return [tuple(getattr(item, key) for key in FIELDS) for item in rows]


def verify():
    observation = read("observation.log").decode()
    assert "646e5b5a2d294a200dfeee25558963ca50141b6dc5c08c1dd6880607e0c35a57  /sim/arducopter" in observation
    assert "ad7578018a907ce4ff8a898cc106efb686d2084f26eda8bbcf62133ff0b4613b  /sim/eeprom.bin" in observation

    def click(label):
        stamp = re.search(rf"(?m)^(\S+Z): click \(\d+,\d+\) label {label}$", observation)[1]
        return int(datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp() * 1_000_000)

    records = list(tlog(gzip.decompress(read("vehicle-1.tlog.gz"))))
    out = [msg for _, msg in records if msg.get_srcSystem() == 255]
    writes = {"FENCE_POINT", "MISSION_COUNT", "MISSION_ITEM_INT", "MISSION_ITEM", "MISSION_CLEAR_ALL",
              "MISSION_WRITE_PARTIAL_LIST", "MISSION_SET_CURRENT", "PARAM_SET", "PARAM_EXT_SET", "SET_MODE"}
    assert not any(m.get_type() in writes for m in out)
    assert not any(m.get_type() == "FILE_TRANSFER_PROTOCOL" and bytes(m.payload)[2] in set(range(6, 14))
                   for m in out)
    hearts = [m for _, m in records if m.get_type() == "HEARTBEAT" and m.get_srcSystem() == 1]
    assert hearts and all(not (m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED) for m in hearts)
    order = ("MISSION_REQUEST_LIST", "MISSION_COUNT", *(("MISSION_REQUEST_INT", "MISSION_ITEM_INT") * 4), "MISSION_ACK")
    fence = [(ts, m) for ts, m in records if getattr(m, "mission_type", -1) == mav.MAV_MISSION_TYPE_FENCE
             and m.get_type() in order]
    assert len(fence) == 2 * len(order)
    transactions = [fence[i:i + len(order)] for i in range(0, len(fence), len(order))]
    assert transactions[0][-1][0] < click("plan")
    assert all(click("fence-read-confirmed") <= ts < click("independent") for ts, _ in transactions[-1])
    for transaction in transactions:
        messages = [m for _, m in transaction]
        assert tuple(m.get_type() for m in messages) == order
        assert messages[1].count == 4 and messages[-1].type == mav.MAV_MISSION_ACCEPTED
        assert [m.seq for m in messages[2:-1:2]] == list(range(4))
        for i, m in enumerate(messages):
            sender, receiver = ((1, 1), (255, 190)) if i % 2 else ((255, 190), (1, 1))
            assert (m.get_srcSystem(), m.get_srcComponent()) == sender
            assert (m.target_system, m.target_component) == receiver
    decoder = mav.MAVLink(None)
    decoder.robust_parsing = True
    independent = decoder.parse_buffer(read("independent.bin"))
    counts = [m.count for m in independent if m.get_type() == "MISSION_COUNT"
              and (m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component, m.mission_type)
              == (1, 1, 252, 191, mav.MAV_MISSION_TYPE_FENCE)]
    assert counts == [4]
    returned = [m for m in independent if m.get_type() == "MISSION_ITEM_INT"
                and (m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component, m.mission_type)
                == (1, 1, 252, 191, mav.MAV_MISSION_TYPE_FENCE)]
    assert [m.seq for m in returned] == list(range(4))
    assert all(fields([m for _, m in transaction[3:-1:2]]) == fields(returned)
               for transaction in transactions)
    assert [m.command for m in returned] == [5001, 5001, 5001, 5004]
    assert [m.param1 for m in returned] == [3, 3, 3, 25]
    assert [(m.x, m.y) for m in returned] == [
        (-353640000, 1491639999), (-353620000, 1491639999), (-353630000, 1491670000), (-353630000, 1491658000)]

    archive = json.loads(read("archive-comparison.json"))
    assert archive["release_files"] == archive["matching"] == 1317
    assert not archive["missing"] and not archive["changed"]
    hashes = json.loads(read("screen-sha256.json"))
    assert hashes.keys() == {"fence-grid.png", "read-confirm.png", "fence-read-confirmed.png", "independent.png"}
    for name, expected in hashes.items():
        assert hashlib.sha256(read(name)).hexdigest() == expected
    print(f"PASS {len(transactions)} stock fence reads, 13 matching fields, {len(hearts)} disarmed heartbeats")


if __name__ == "__main__":
    verify()
