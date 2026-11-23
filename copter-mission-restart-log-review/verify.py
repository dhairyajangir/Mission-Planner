"""Compare recorded mission item starts on the firmware clock. Reads archived files only."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = ROOT / "sitl-evidence"
sys.path.insert(0, str(ARCHIVES / "python"))
from pymavlink.DFReader import DFReader_binary

ITEM_FIELDS = ("CTot", "CNum", "CId", "Prm1", "Prm2", "Prm3", "Prm4", "Lat", "Lng", "Alt", "Frame")
CASES = {
    "loiter-centered": ("e10e426681232d9af502e1ef2efe13f82f63fa8646296d0dde49233003d71650",
                        "98a567688fd37c09343eb1f1c59fb6ef3cc6bf8c9a06f21dd74602ce5efedb60"),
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
    kinds = ["VER", "PARM", "MODE", "CMD", "MISE", "MSG", "ARM"]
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
    pause_mode = 5 if case in ("loiter-centered", "resume") else 17
    pause, = (x.TimeUS for x in data["MODE"] if x.ModeNum == pause_mode)
    assert [x.CNum for x in data["CMD"]] == [0, 1, 2, 3]
    assert all(x.TimeUS < pause for x in data["CMD"])
    items = [tuple(getattr(x, key) for key in ITEM_FIELDS) for x in data["CMD"]]
    starts = data["MISE"]
    assert [x.CNum for x in starts if x.TimeUS < pause] == [1, 2]
    returned = [x.TimeUS for x in data["MODE"] if x.ModeNum == 3 and x.TimeUS > pause]
    if case == "resume":
        assert not returned and not any(x.TimeUS >= pause for x in starts)
        assert any(x.TimeUS > pause and x.Message == "Auto: Missing Takeoff Cmd" for x in data["MSG"])
    else:
        reentry, = returned
        post = [x for x in starts if x.TimeUS > pause]
        assert all(x.TimeUS > reentry for x in post)
        for start in post:
            assert tuple(getattr(start, key) for key in ITEM_FIELDS) == items[start.CNum], (case, start.CNum)
        disarm, = (x.TimeUS for x in data["ARM"] if x.ArmState == 0 and x.TimeUS > reentry)
        before_disarm = [1, 2, 3] if setting else [2, 3]
        assert [x.CNum for x in post if x.TimeUS < disarm] == before_disarm
        assert [(x.CNum, x.TimeUS - disarm) for x in post if x.TimeUS >= disarm] == [(1, 2499)]
        offsets = [(x.CNum, x.TimeUS - reentry) for x in post]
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
    missions = [inspect(case) for case in CASES]
    assert all(items == missions[0] for items in missions)
    print("Four pre-pause mission items matched across four archives. "
          "All ten item starts after the three returns matched their stored item in eleven fields. "
          "Each successful session logged item 1 again after disarm. The refused case never returned to AUTO.")
