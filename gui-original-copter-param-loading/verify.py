"""Replay raw MAVLink traffic and verify retained original-release observation evidence."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as MAV


def packets(path):
    reader = gzip.open if path.suffix == ".gz" else open
    with reader(path, "rb") as stream:
        data = stream.read()
    decoder = MAV.MAVLink(None)
    position = 0
    while position < len(data):
        start = data[position]
        assert start in (253, 254), (path, position)
        length = data[position + 1] + (8 if start == 254 else 12)
        if start == 253 and data[position + 2] & 1:
            length += 13
        yield decoder.decode(bytearray(data[position:position + length]))
        position += length
    assert position == len(data)


def wire_summary(directory):
    summary = {}
    for name in ("client-wire", "to-simulator", "simulator-wire", "to-client"):
        path = directory / (name + ".bin")
        if not path.exists():
            path = path.with_suffix(".bin.gz")
        messages = list(packets(path))
        names = Counter(m.get_type() for m in messages)
        commands = Counter(m.command for m in messages if m.get_type() == "COMMAND_LONG")
        heartbeat = [m for m in messages if m.get_type() == "HEARTBEAT" and m.get_srcSystem() == 1 and m.get_srcComponent() == 1]
        param = [m for m in messages if m.get_type() == "PARAM_VALUE"]
        summary[name] = {
            "messages": dict(names), "commands": dict(commands),
            "vehicle_heartbeats": len(heartbeat), "armed_heartbeats": sum(bool(m.base_mode & 128) for m in heartbeat),
            "unique_parameters": len({m.param_id for m in param}),
            "reported_totals": sorted({m.param_count for m in param}),
        }
    return summary


def common(directory):
    archive = json.loads((directory / "archive-comparison.json").read_text())
    assert archive["matching"] == archive["release_files"] == 1317 and not archive["missing"] and not archive["changed"]
    profile = ET.parse(directory / "initial-user-config.xml").getroot()
    assert profile.findtext("Params_BG") == "true" and profile.findtext("UseMavFtpParams") == "false"
    return (directory / "release.log").read_text(encoding="utf8", errors="replace")


def verify():
    first = common(HERE)
    manual = common(HERE / "manual")
    assert "appload time" not in first and (HERE / "link.log").stat().st_size == 0
    assert "Waiting for connection" in (HERE / "copter.log").read_text()
    assert "appload time" in manual and "HB Selection 1-1 seen 2" in manual and "TCP Open 127.0.0.1 5765" in manual
    modals = (HERE / "manual/windows-blocked.txt").read_text()
    assert '"Connecting Mavlink"' in modals and '"Cancel"' in modals
    log = (HERE / "manual/link.log").read_text()
    hb = [int(x) for x in re.findall(r"vehicle heartbeat base_mode=(\d+)", log)]
    assert len(hb) == 17 and all((x & 128) == 0 for x in hb)
    assert "PARAM_" not in log and "ConfigParamLoading" not in manual
    images = json.loads((HERE / "reviewed-images.json").read_text())
    for path, expected in images.items():
        assert hashlib.sha256((HERE / path).read_bytes()).hexdigest() == expected, path
    late = HERE / "handshake"
    release = common(late)
    wire = wire_summary(late)
    allowed = wire["to-simulator"]
    assert set(allowed["commands"]).issubset({511, 512, 520, 42428})
    assert set(allowed["messages"]).issubset({"HEARTBEAT","PARAM_REQUEST_READ","PARAM_REQUEST_LIST","REQUEST_DATA_STREAM","TIMESYNC","AUTOPILOT_VERSION_REQUEST","STATUSTEXT","COMMAND_LONG"})
    assert wire["to-client"]["unique_parameters"] <= 12
    assert wire["to-client"]["vehicle_heartbeats"] > 0 and wire["to-client"]["armed_heartbeats"] == 0
    incoming = wire["to-client"]
    original = wire["simulator-wire"]
    assert gzip.decompress((late / "client-wire.bin.gz").read_bytes()) == gzip.decompress((late / "to-simulator.bin.gz").read_bytes())
    assert allowed["messages"]["STATUSTEXT"] == 3 and allowed["messages"]["AUTOPILOT_VERSION_REQUEST"] == 1
    assert allowed["messages"]["PARAM_REQUEST_LIST"] == 3 and incoming["messages"]["AUTOPILOT_VERSION"] == 2
    assert incoming["unique_parameters"] == 12 and original["unique_parameters"] == 1431
    assert incoming["reported_totals"] == [1418, 1431]
    assert {k: v for k, v in incoming["messages"].items() if k != "PARAM_VALUE"} == {k: v for k, v in original["messages"].items() if k != "PARAM_VALUE"}
    assert "Open MissionPlanner.GCSViews.ConfigurationView.ConfigParamLoading Loading" in release
    assert "TotalReceived 12 TotalReported 1431" in release
    window = (late / "windows-first-entry.txt").read_text()
    assert '"Retry Now"' in window and '"Paramaters are still loading. Many screens will not work untill all Parameters are loaded. "' in window
    actions = (late / "observation.log").read_text()
    assert re.findall(r"click \d+ \d+ (.+)", actions) == ["connect", "setup", "first-entry"]
    return {"release_members": 1317, "reported_parameters": 1431, "visible_parameters_received": 12,
            "simulator_unique_parameters": original["unique_parameters"], "stock_page_open_logged": True,
            "retry_control_visible": True, "retry_clicked": False, "list_requests": allowed["messages"]["PARAM_REQUEST_LIST"],
            "vehicle_heartbeats": incoming["vehicle_heartbeats"], "armed_heartbeats": incoming["armed_heartbeats"]}


if __name__ == "__main__":
    result = wire_summary(Path(sys.argv[1])) if len(sys.argv) == 2 else verify()
    print(json.dumps(result, indent=2))
