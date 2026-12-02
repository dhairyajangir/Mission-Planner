"""Verify the bounded passive interval and the manual TCP recovery control."""
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path
import sys

PACKAGE = Path(__file__).resolve().parent
HERE = PACKAGE
sys.path.insert(0, str(PACKAGE.parent / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav


def timeline(name):
    lines = (HERE / name).read_text(encoding="utf-8").splitlines()
    entries = [(Decimal(stamp), event) for stamp, event in (line.split(" ", 1) for line in lines)]
    assert entries == sorted(entries)
    return entries


def vehicle_frames(name):
    decoder = mav.MAVLink(None)
    decoder.robust_parsing = True
    data = gzip.decompress((HERE / name).read_bytes())
    packets = decoder.parse_buffer(data)
    vehicle = [m for m in packets if (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)]
    heartbeats = [m for m in vehicle if m.get_type() == "HEARTBEAT"]
    assert len(heartbeats) >= 2 and all(
        m.type == mav.MAV_TYPE_QUADROTOR and not (m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED)
        for m in heartbeats
    )
    times = [m.time_boot_ms for m in vehicle if m.get_type() == "ATTITUDE"]
    assert len(times) >= 2 and times == sorted(times)
    return times, len(heartbeats)


def verify():
    events = timeline("link.log")
    actions = timeline("actions.log")
    assert [event for _, event in events] == [
        "LISTEN 0", "GUI_SESSION 1", "WITHHOLD 1", "CLOSE_GUI 1",
        "ENABLE_NEW_GUI 2", "GUI_SESSION 2", "OBSERVATION_END 2",
    ]
    action_time = {event: stamp for stamp, event in actions}
    start = action_time["start passive reconnect window"]
    end = action_time["end passive reconnect window"]
    between = [event for stamp, event in actions if start < stamp < end]
    assert between == ["capture passive-30", "capture passive-60", "capture passive-75"]
    assert events[4][0] <= start and end - start >= 75
    clicks = [stamp for stamp, event in actions if event == "click connection toolbar"]
    assert clicks and all(stamp >= end for stamp in clicks)
    assert clicks[0] < events[5][0] < action_time["capture restored"]
    assert action_time["capture healthy"] < events[2][0] < action_time["capture closed"] <= start
    assert action_time["capture restored"] < action_time["capture confirmed"] < events[-1][0]

    first, first_count = vehicle_frames("down-1.bin.gz")
    gap, gap_count = vehicle_frames("during-1.bin.gz")
    second, second_count = vehicle_frames("down-2.bin.gz")
    assert first[-1] < gap[0] <= gap[-1] < second[0]

    release = gzip.decompress((HERE / "full-release.log.gz").read_bytes()).decode("utf-8", errors="replace")
    assert "doAutoReconnect" not in release and "tcp reconnect" not in release
    archive = json.loads((HERE / "archive-comparison.json").read_bytes())
    assert archive["matching"] == archive["release_files"] == 1317
    assert not archive["missing"] and not archive["changed"]
    hashes = json.loads((HERE / "screen-sha256.json").read_bytes())
    assert hashes.keys() == {"healthy.png", "closed.png", "passive-30.png", "passive-60.png",
                             "passive-75.png", "restored.png", "confirmed.png"}
    for name, expected in hashes.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected
    print(f"PASS no replacement socket in {end - start:.3f}s; manual reconnect followed")
    print(f"PASS {first_count}, {gap_count}, {second_count} disarmed heartbeats before, during and after the outage")


def verify_partial():
    folder = PACKAGE / "run5-settled-partial"
    wire = (folder / "link.log").read_text(encoding="utf-8").splitlines()
    actions = (folder / "actions.log").read_text(encoding="utf-8").splitlines()
    assert [line.split(" ", 1)[1] for line in wire] == [
        "LISTEN 0", "GUI_SESSION 1", "WITHHOLD 1", "CLOSE_GUI 1", "ENABLE_NEW_GUI 2",
    ]
    assert [line.split(" ", 1)[1] for line in actions] == [
        "capture healthy", "capture stale", "capture closed",
        "start passive reconnect window", "capture passive-30",
    ]
    stamp = lambda line: Decimal(line.split(" ", 1)[0])
    assert stamp(wire[-1]) <= stamp(actions[-2])
    elapsed = stamp(actions[-1]) - stamp(actions[-2])
    assert elapsed >= 30
    release = gzip.decompress((folder / "release.log.gz").read_bytes())
    assert b"Done 0 15968" in release
    archive = json.loads((folder / "archive-comparison.json").read_bytes())
    assert archive["matching"] == archive["release_files"] == 1317
    assert not archive["missing"] and not archive["changed"]
    hashes = json.loads((folder / "screen-sha256.json").read_bytes())
    assert hashes.keys() == {"healthy.png", "closed.png", "passive-30.png"}
    for name, expected in hashes.items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == expected
    print(f"PASS partial repeat captured a disconnected GUI after {elapsed:.3f}s")


if __name__ == "__main__":
    verify()
    verify_partial()
