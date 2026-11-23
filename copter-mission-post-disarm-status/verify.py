"""Compare recorded mission status with onboard arm state and height. Archive files only."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

ARCHIVES = Path(__file__).resolve().parents[1] / "sitl-evidence"
sys.path.insert(0, str(ARCHIVES / "python"))
from pymavlink import mavutil

TEXT = "Mission: 1 Takeoff"


def onboard(folder, expected_digest):
    path = ARCHIVES / folder / "logs/00000001.BIN"
    assert sha256(path.read_bytes()).hexdigest() == expected_digest
    stream = mavutil.mavlink_connection(str(path))
    records = defaultdict(list)
    types = ["ARM", "MODE", "MSG", "MISE", "POS"]
    try:
        for record in iter(lambda: stream.recv_match(type=types), None):
            records[record.get_type()].append(record)
    finally:
        stream.close()
    assert [r.ArmState for r in records["ARM"]] == [1, 0]
    item_one = [r.TimeUS for r in records["MISE"] if r.CNum == 1 and r.CId == 22]
    assert item_one == [r.TimeUS for r in records["MSG"] if r.Message == TEXT]
    return records, item_one


def verify():
    folder = "archive-copter-mission-disarm-observe"
    records, starts = onboard(folder, "1e0ef4b914620b10f1bfbbfa03e7082d2a6930818ca962643caf25fc285265be")
    disarm = records["ARM"][-1].TimeUS
    assert disarm == 84404558 and starts == [45044475, 84407057]
    assert [r.TimeUS for r in records["MSG"] if r.Message == "Disarming motors"] == [disarm]
    assert [r.CNum for r in records["MISE"] if r.TimeUS >= disarm] == [1]
    positions = [r for r in records["POS"] if r.TimeUS >= starts[-1]]
    heights = [r.RelHomeAlt for r in positions]
    assert (len(positions), positions[0].TimeUS, positions[-1].TimeUS) == (56, 84449540, 89949839)
    assert (round(min(heights), 5), round(max(heights), 5)) == (0.00656, 0.01774)

    raw = (ARCHIVES / folder / "results.json").read_bytes()
    assert sha256(raw).hexdigest() == "656d61b6a50562736d2774bc1f0234b97e89c0bef28cc2b77d1b2f7c95d62943"
    events = json.loads(raw)["events"]
    late, = [i for i, e in enumerate(events) if e.get("text") == TEXT]
    assert (events[late - 1].get("text"), events[late]["seconds"]) == ("Disarming motors", 85.365)
    heartbeats = [e for e in events[late + 1:] if e["type"] == "HEARTBEAT"]
    assert len(heartbeats) == 6 and all(e["mode"] == 3 and e["armed"] is False for e in heartbeats)
    assert (heartbeats[0]["seconds"], heartbeats[-1]["seconds"]) == (85.994, 90.998)
    numbered = [e["seq"] for e in events[late + 1:] if e["type"] == "MISSION_CURRENT"]
    assert numbered == [1] * 22

    other, other_starts = onboard("archive-copter-mission-restart",
        "b4ff8db6ed2967ae07a40089c2e1c0b53f27a0009a04f94340040e7fcce0e952")
    assert other_starts == [45044475, 56902230, 84721931]
    arm, disarm = [r.TimeUS for r in other["ARM"]]
    returned = [r.TimeUS for r in other["MODE"] if r.ModeNum == 3][-1]
    assert arm < returned < other_starts[1] < disarm < other_starts[2]
    assert other_starts[1] - returned == other_starts[2] - disarm == 2499
    positions = other["POS"]
    before = max((r for r in positions if r.TimeUS < other_starts[1]), key=lambda r: r.TimeUS)
    after = min((r for r in positions if r.TimeUS > other_starts[1]), key=lambda r: r.TimeUS)
    assert (before.TimeUS, after.TimeUS) == (56849751, 56949711)
    assert (round(before.RelHomeAlt, 3), round(after.RelHomeAlt, 3)) == (4.993, 4.994)
    print("Post-disarm item start and status at +2.499 ms; 56 near-ground position samples; "
          "6 disarmed AUTO heartbeats and 22 item-1 reports.")
    print("Separate restart recording has both an armed item-1 status near 5 m and a post-disarm item-1 status.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    verify()
