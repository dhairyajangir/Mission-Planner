"""Verify the stock PLAN rally capture against the standalone readback."""
from datetime import datetime
import gzip
import json
from pathlib import Path
import re
import struct
import sys

from verify import FIELDS, digest

HERE = Path(__file__).resolve().parent
PLAN = HERE / "stock-plan"
SHOTS = {
    "rally-ready.png": "42802705b25db90f91a25783b9b67eefb2a8201e524297c80b1e9d3074307f82",
    "rally-read.png": "59912e6ac526bb023952c4c2b77587c39bfff009c9833b06bada8ec579fc95b9",
    "rally-read-confirmed.png": "9f93908a67e9c919c8fe9306a1d0567cd12c0f213189e4b46620f41426bd30e5",
}


def tlog_records(data, mavlink):
    decoder = mavlink.MAVLink(None)
    offset = 0
    while offset < len(data):
        stamp = struct.unpack_from(">Q", data, offset)[0]
        start = offset + 8
        version, payload, flags = data[start:start + 3]
        lengths = {254: 8, 253: 12 + (13 if flags & 1 else 0)}
        end = start + lengths[version] + payload
        assert end <= len(data)
        yield stamp, decoder.decode(bytearray(data[start:end]))
        offset = end


def verify_plan(root):
    sys.path.insert(0, str(root / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega

    standalone = json.loads((HERE / "run2/result.json").read_text())
    observation = (PLAN / "observation.log").read_text()
    assert standalone["binary_sha256"] + "  /sim/arducopter" in observation
    assert standalone["archive_eeprom_sha256"] + "  /sim/eeprom.bin" in observation
    assert "127.0.0.1" in (PLAN / "initial-user-config.xml").read_text()
    assert not re.search(r"(?m)^\s*(?!lo:)[\w-]+:", observation.split("Inter-|", 1)[-1].split("total", 1)[0])
    archive = json.loads((PLAN / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317
    assert archive["changed"] == archive["missing"] == []
    visitor = PLAN / "vehicle.tlog.gz"
    assert digest(visitor) == "981eaa4461b9129accc8f063b48d423742978ab8e5380471044876a9d38091c4"
    records = list(tlog_records(gzip.decompress(visitor.read_bytes()), ardupilotmega))
    assert len(records) == 12101
    gcs = [msg for _, msg in records if msg.get_srcSystem() == 255]
    prohibited = {
        "SET_MODE", "PARAM_SET", "PARAM_EXT_SET", "MISSION_CLEAR_ALL", "MISSION_SET_CURRENT",
        "MISSION_WRITE_PARTIAL_LIST", "MISSION_ITEM", "MISSION_ITEM_INT", "MISSION_COUNT", "RALLY_POINT",
    }
    assert not any(msg.get_type() in prohibited for msg in gcs)
    commands = {msg.command for msg in gcs if msg.get_type() in ("COMMAND_INT", "COMMAND_LONG")}
    assert commands == {511, 512, 520, 42428}
    heartbeats = [msg for _, msg in records if msg.get_type() == "HEARTBEAT" and msg.get_srcSystem() == 1]
    assert len(heartbeats) == 161 and all(not msg.base_mode & 128 for msg in heartbeats)
    order = ("MISSION_REQUEST_LIST", "MISSION_COUNT", "MISSION_REQUEST_INT", "MISSION_ITEM_INT",
             "MISSION_REQUEST_INT", "MISSION_ITEM_INT", "MISSION_ACK")
    transfers = [(stamp, msg) for stamp, msg in records if msg.get_type() in order]
    assert len(transfers) == 2 * len(order)

    def clicked(label):
        stamp = re.search(rf"(?m)^(\S+Z): click \(\d+,\d+\) label {label}$", observation)[1]
        return int(datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp() * 1_000_000)

    first, second = transfers[:len(order)], transfers[len(order):]
    assert first[-1][0] < clicked("plan")
    assert clicked("rally-ready") < clicked("rally-read") < clicked("rally-read-confirmed")
    assert all(clicked("rally-read-confirmed") <= stamp < clicked("disconnect") for stamp, _ in second)
    for transfer in (first, second):
        messages = [msg for _, msg in transfer]
        assert tuple(msg.get_type() for msg in messages) == order
        for idx, message in enumerate(messages):
            sender, receiver = ((1, 1), (255, 190)) if idx % 2 else ((255, 190), (1, 1))
            assert (message.get_srcSystem(), message.get_srcComponent()) == sender
            assert (message.target_system, message.target_component) == receiver
            assert message.mission_type == 2
        assert messages[1].count == 2 and messages[-1].type == 0
        assert [messages[i].seq for i in (2, 4)] == [0, 1]
        items = [{key: getattr(messages[i], key) for key in FIELDS} for i in (3, 5)]
        assert items == standalone["items"]
    for name, sha256 in SHOTS.items():
        assert digest(PLAN / name) == sha256


if __name__ == "__main__":
    verify_plan(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent)
    print("PASS stock PLAN rally display capture and both read transactions")
