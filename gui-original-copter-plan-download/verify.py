"""Decode and compare both preserved mission downloads without opening a network connection."""
from collections import Counter
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import struct

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SHARED = runpy.run_path(str(REPO / "gui-original-copter-adsb-display/verify.py"))
MAV = SHARED["mavlink"]
FIXTURE = REPO / "sitl-evidence/command-ack-mavproxy_mission_normal_retry/eeprom.bin"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(message):
    names = ["seq", "command", "frame", "current", "autocontinue", "param1", "param2", "param3",
             "param4", "x", "y", "z", "mission_type"]
    return {key: getattr(message, key) for key in names}


def release_messages(tlog):
    pos = 0
    decoder = MAV.MAVLink(None)
    # records() validates the complete file, including each dialect CRC and the timestamp boundary.
    for stamp, sender, component, kind, body in SHARED["records"](tlog):
        start = pos + 8
        length = (12 + tlog[start + 1] + (13 if tlog[start + 2] & 1 else 0)
                  if tlog[start] == 253 else 8 + tlog[start + 1])
        message = decoder.decode(bytearray(tlog[start:start + length]))
        pos = start + length
        yield stamp, message
    require(pos == len(tlog), "unread telemetry")


def verify():
    archive = json.loads((HERE/"archive-comparison.json").read_text())
    require(archive["release_files"] == 1317 and not archive["missing"] and not archive["changed"], "release integrity")
    require(archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9", "archive")
    fixture_hash = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    log = (HERE/"observation.log").read_text()
    require(fixture_hash == "29182d3244341fec48b83471378dafd2e4333f1dd0426c6c2e4c6d5cc94d2b6e" and
            fixture_hash + "  /sim/eeprom.bin" in log, "seed provenance")
    clicked = re.search(r"(?m)^(\S+Z): click \(1121,445\) label read$", log).group(1)
    start = int(datetime.fromisoformat(clicked.replace("Z", "+00:00")).timestamp()) * 1000000
    gui = list(release_messages(gzip.decompress((HERE/"vehicle.tlog.gz").read_bytes())))
    operations = [(ts, m) for ts, m in gui if m.get_msgId() in {39, 40, 41, 43, 44, 45, 47, 51, 73}]
    require([m.get_msgId() for _, m in operations] == [43, 44, 51, 73, 51, 73, 47], "unexpected mission transaction")
    require(all(start <= ts < start + 10_000_000 for ts, _ in operations), "click interval")
    for _, m in operations:
        if m.get_msgId() in (43, 51, 47):
            require((m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component) == (255, 190, 1, 1), "GUI request address")
        else:
            require((m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component) == (1, 1, 255, 190), "GUI response address")
    require(operations[-1][1].type == 0, "GUI acknowledgement")
    independent = MAV.MAVLink(None).parse_buffer((HERE/"independent.bin").read_bytes())
    retained = [m for m in independent if m.get_msgId() in (44, 73)]
    require([m.get_msgId() for m in retained] == [44, 73, 73], "independent response sequence")
    require(all((m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component) == (1, 1, 245, 190)
                for m in retained), "independent response address")
    for key, msgid in (("list",43), ("item0",51), ("item1",51), ("ack",47)):
        m = MAV.MAVLink(None).decode(bytearray((HERE/f"request-{key}.bin").read_bytes()))
        require((m.get_srcSystem(),m.get_srcComponent(),m.get_msgId(),m.target_system,m.target_component)==(245,190,msgid,1,1), key)
        if msgid == 51:
            require(m.seq == int(key[-1]), key)
    count = operations[1][1].count
    items = [fields(m) for _,m in operations if m.get_msgId() == 73]
    require(count == retained[0].count == len(items) == 2 and items == [fields(m) for m in retained[1:]], "per-field comparison")
    require([x["seq"] for x in items] == [0,1] and items[1]["command"] == 16 and
            (items[1]["x"],items[1]["y"],items[1]["z"],items[1]["frame"],items[1]["param1"]) ==
            (-353625000,1491660000,25.0,3,2.0), "waypoint fixture")
    heartbeats = [m for _,m in gui if m.get_msgId()==0 and m.get_srcSystem()==m.get_srcComponent()==1]
    commands = Counter(m.command for _,m in gui if m.get_srcSystem()==255 and m.get_msgId() in (75,76))
    require(heartbeats and all(not(m.base_mode & 128) for m in heartbeats) and set(commands)=={511,512,520,42428}, "idle simulator")
    require(not any(m.get_srcSystem()==255 and m.get_msgId() in (11,23,38,39,41,44,45,73) for _,m in gui), "unexpected outgoing change")
    hashes = json.loads((HERE/"reviewed-images.json").read_text())
    for name, digest in hashes.items():
        require(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==digest,name)
    return dict(gui_count=count, independent_count=retained[0].count, items=items, vehicle_heartbeats=len(heartbeats),
                armed_heartbeats=0, upload_messages=0, mission_start_commands=0, release_files=1317)


if __name__ == "__main__":
    print(json.dumps(verify(),indent=2))
