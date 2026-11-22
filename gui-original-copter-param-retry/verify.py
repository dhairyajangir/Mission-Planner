"""Verify the retained Retry Now and automatic SETUP reload using local evidence."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "gui-original-copter-param-loading/verify.py"))


def verify():
    first = HERE / "observed"
    run = HERE / "connected"
    for directory in (first, run):
        PREVIOUS["common"](directory)
    for name, expected in json.loads((HERE / "reviewed-images.json").read_text()).items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected, name

    previous = PREVIOUS["wire_summary"](first)
    assert previous["to-simulator"]["messages"].get("PARAM_REQUEST_LIST", 0) == 0
    assert "Done open 1 1" in (first / "release.log").read_text(errors="replace")
    assert not (first / "events.txt").exists() and previous["to-client"]["unique_parameters"] == 12

    time_ns, end = {}, {}
    for line in (run / "events.txt").read_text().splitlines():
        timestamp, name, offset = line.split()
        time_ns[name], end[name] = int(timestamp), int(offset)
    stages = ["before-retry", "after-click", "foreground-check", "before-gate", "after-gate", "settled"]
    assert list(time_ns) == stages and list(time_ns.values()) == sorted(time_ns.values())
    assert list(end.values()) == sorted(end.values())
    log = (run / "release.log").read_bytes()
    before = log[:end["before-retry"]]
    assert b"Open MissionPlanner.GCSViews.ConfigurationView.ConfigParamLoading Loading" in before
    assert b"TotalReceived 12 TotalReported 1431" in before
    assert before.index(b"Get Param whole list retry 1") < before.index(b"Get Param whole list retry 2") < before.index(b"Get param 10 by 10")
    assert b"getParamList 1 1" not in before
    assert b"getParamList 1 1" in log[end["before-retry"]:end["after-click"]]
    assert b"list count 1431" not in log[:end["after-gate"]]
    after = log[end["after-gate"]:end["settled"]]
    assert after.index(b"list count 1431, rcvd total 1431 indexseen count 1431") < after.index(b"Open MissionPlanner.GCSViews.InitialSetup HWConfig") < after.index(b"TotalReceived 1431 TotalReported 1431")
    assert log.count(b"Open MissionPlanner.GCSViews.InitialSetup HWConfig") == 2
    assert '"Retry Now"' in (run / "windows-first-entry.txt").read_text()
    assert '"Getting Params 1"' in (run / "windows-retry-progress.txt").read_text()
    assert '">> Mandatory Hardware"' in (run / "windows-after-release.txt").read_text()
    capture = (run / "capture.sh").read_text()
    assert capture.count("click 1") > 0 and "xdotool" not in capture.split("mark after-click\n", 1)[1]

    requests = [int(x) for x in re.findall(r"forward PARAM_REQUEST_LIST (\d+)", (run / "link.log").read_text())]
    assert len(requests) == 5 and requests == sorted(requests)
    assert requests[2] < time_ns["before-retry"] < time_ns["after-click"] < requests[3] < time_ns["foreground-check"]
    assert time_ns["after-gate"] < requests[4] < time_ns["settled"]
    wire = PREVIOUS["wire_summary"](run)
    allowed, vehicle = wire["to-simulator"], wire["to-client"]
    assert gzip.decompress((run / "client-wire.bin.gz").read_bytes()) == gzip.decompress((run / "to-simulator.bin.gz").read_bytes())
    assert allowed["messages"]["PARAM_REQUEST_LIST"] == len(requests)
    assert set(allowed["messages"]) <= {"HEARTBEAT", "REQUEST_DATA_STREAM", "STATUSTEXT", "COMMAND_LONG", "AUTOPILOT_VERSION_REQUEST", "PARAM_REQUEST_LIST", "TIMESYNC", "PARAM_REQUEST_READ"}
    assert set(allowed["commands"]) == {512, 520, 42428}
    assert vehicle["unique_parameters"] == wire["simulator-wire"]["unique_parameters"] == 1431
    assert vehicle["vehicle_heartbeats"] == 40 and vehicle["armed_heartbeats"] == 0
    return {
        "before_retry": 12, "after_retry": vehicle["unique_parameters"], "reported_parameters": 1431,
        "background_list_requests_before_click": 3, "foreground_list_requests_before_release": 1,
        "list_requests_after_release": 1, "set_up_reloaded": True,
        "vehicle_heartbeats": vehicle["vehicle_heartbeats"], "armed_heartbeats": vehicle["armed_heartbeats"],
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
