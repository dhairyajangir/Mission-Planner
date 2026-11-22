"""Compare recorded mission item starts on the firmware clock. Reads archived files only."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = ROOT / "sitl-evidence"
sys.path.insert(0, str(ARCHIVES / "python"))
from pymavlink.DFReader import DFReader_binary

CASES = {
    "restart": ("b4ff8db6ed2967ae07a40089c2e1c0b53f27a0009a04f94340040e7fcce0e952",
                "0319a8ef4a2f530214c0a55139e045bd10e42c8a0bdd5430986260cfecbd9248"),
    "resume-2": ("c747c074e7209926a2fcf665f20683f895a98bb110921ea8708a106d203a2035",
                 "6ce7e197550c29815d517260a87feb335d8c9385a20b58447de359501224d5b5"),
    "resume": ("688a658eb78030569b9c2924a14dbe5b3d2266aaf6fb121e068a37146e748773",
               "c1020acb3d766099446efad6cb24bc10bd62ec54da5642839c334e503c1f40b7"),
}
FIRMWARE_SHA = "646e5b5a2d294a200dfeee25558963ca50141b6dc5c08c1dd6880607e0c35a57"


def inspect(case):
    directory = ARCHIVES / ("archive-copter-mission-" + case)
    log = directory / "logs/00000001.BIN"
    report = directory / "results.json"
    assert tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (log, report)) == CASES[case]
    client = json.loads(report.read_bytes())
    assert client["binary_sha256"] == FIRMWARE_SHA
    kinds = ["VER", "PARM", "MODE", "CMD", "MISE", "MSG"]
    data = {kind: [] for kind in kinds}
    stream = DFReader_binary(str(log))
    try:
        while (record := stream.recv_match(type=kinds)) is not None:
            if record.get_type() != "PARM" or record.Name == "MIS_RESTART":
                data[record.get_type()].append(record)
    finally:
        stream.close()
    assert {x.GH for x in data["VER"]} == {int("72b23820", 16)}
    setting = int(case == "restart")
    assert {x.Value for x in data["PARM"]} == {setting}
    assert client["checks"]["resume_option"] == {"passed": True, "value": setting}
    pause_mode = 5 if case == "resume" else 17
    pause, = (x.TimeUS for x in data["MODE"] if x.ModeNum == pause_mode)
    assert [x.CNum for x in data["CMD"]] == [0, 1, 2, 3]
    assert all(x.TimeUS < pause for x in data["CMD"])
    items = [tuple(getattr(x, k) for k in x._fieldnames if k != "TimeUS") for x in data["CMD"]]
    starts = data["MISE"]
    assert [x.CNum for x in starts if x.TimeUS < pause] == [1, 2]
    returned = [x.TimeUS for x in data["MODE"] if x.ModeNum == 3 and x.TimeUS > pause]
    if case == "resume":
        assert not returned and not any(x.TimeUS >= pause for x in starts)
        assert any(x.TimeUS > pause and x.Message == "Auto: Missing Takeoff Cmd" for x in data["MSG"])
    else:
        reentry, = returned
        offsets = [(x.CNum, x.TimeUS - reentry) for x in starts if x.TimeUS > pause]
        expected = [(1, 2499), (2, 4998)] if setting else [(2, 2499)]
        assert offsets[:len(expected)] == expected and offsets[len(expected)][0] == 3
    if case == "restart":
        events = client["events"]
        marker, = (i for i, x in enumerate(events) if x["type"] == "AUTO_restart_requested")
        after = events[marker + 1:]
        assert next(x["seq"] for x in after if x["type"] == "MISSION_CURRENT") == 2
        assert next(x["seq"] for x in after if x["type"] == "MISSION_ITEM_REACHED") == 1
    return items


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    restart, resumed, rejected = [inspect(case) for case in CASES]
    assert restart == resumed == rejected
    print("Four recorded items match across three archives. Restart re-entered at item 1, "
          "resume at item 2. Re-entry refusal was recorded with restart disabled.")
