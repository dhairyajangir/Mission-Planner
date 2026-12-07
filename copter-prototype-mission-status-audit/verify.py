"""Check historical mission status. No integration driver is imported or executed."""
import ast
from collections import Counter
import csv
import hashlib
from itertools import groupby
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "sitl-evidence"
DRIVERS = ROOT / "custom-gcs/integration"
sys.path.insert(0, str(ARCHIVE / "python"))
from pymavlink import mavutil

FILES = {
    "custom-gcs-flight/flight-run.txt": "567f10d46acff8228bc3a17ab2751e56813c958d0580c3b8e26cee0f469d813d",
    "custom-gcs-flight/flight-track.csv": "c08f84514e74328ca8ffa76bec7b9e484984b149d78b9a1b8cf043895c003d32",
    "custom-gcs-flight-repeat/flight-run.txt": "6589027483d7fe0d2df19ada033dfb0c1e8ebadbcd1766a0eebac0b941a34b26",
    "custom-gcs-flight-repeat/flight-track.csv": "2220818e6e312c913d1a2a5380aff67987e555615a7b54d2f7719c53f9dea0f3",
    "custom-gcs-failsafes/battery-critical-land.txt": "18c2bab55befed6f65a8c74d1bc55cc31d4b4172cf9fa85a54bf43b846ed11fb",
    "custom-gcs-failsafes/battery-critical-land-track.csv": "80b32f83da788a2dcb16ca88302eeab465f6a55bb649ade60eb27918a4219810",
}


def mission_source(name):
    tree = ast.parse((DRIVERS / name).read_text())
    wp, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "wp"]
    spec = {"wp": ast.dump(wp)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and len(n.targets) == 1:
            lhs = ast.unparse(n.targets[0])
            if lhs in ("HOME", "(north, east)", "items"):
                assert lhs not in spec
                spec[lhs] = ast.dump(n.value)
                if lhs == "items":
                    assert len(n.value.elts) == 5
    assert set(spec) == {"wp", "HOME", "(north, east)", "items"}
    calls = {ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert {"mission.upload", "flight.start_mission", "flight.mode_name", "flight.is_armed"} <= calls
    assert ("mission.download" in calls) == (name == "run_flight.py")
    return spec


def history(label, report_file, track_file):
    report = (ARCHIVE / report_file).read_text()
    with (ARCHIVE / track_file).open(newline="") as f:
        rows = list(csv.DictReader(f))
    items = [int(n) for n in re.findall(r"t=\s*[\d.]+ s item (\d+) reached", report)]
    modes = Counter(r["mode"] for r in rows)
    if label == "battery":
        events = ["OK   mission uploaded", "mission start accepted", "s item 1 reached", "s injected",
                  "s heartbeat: ARMED, mode LAND", "s vehicle: Battery Failsafe", "s vehicle: SIM Hit ground",
                  "s vehicle: Disarming motors", "s heartbeat: DISARMED, mode LAND"]
        offsets = [report.index(event) for event in events]
        assert offsets == sorted(offsets)
        assert items == [1] and modes == {"": 7, "AUTO": 126, "LAND": 316}
        land = next(r for r in rows if r["mode"] == "LAND")
        assert (land["seconds"], float(land["relative_alt_m"])) == ("14.0", 14.7)
        assert (rows[-1]["seconds"], float(rows[-1]["relative_alt_m"])) == ("45.5", -0.01)
        assert "last_item_reached" not in rows[0]
    else:
        assert "mission reads back equal" in report and "RESULT all checks passed" in report
        assert "heartbeat: DISARMED, mode AUTO" in report and items == [1, 2, 3, 4]
        assert modes == {"": 7, "AUTO": 830}
        assert [item for item, _ in groupby(r["last_item_reached"] for r in rows)] == ["", "1", "2", "3", "4"]
    print(label, len(rows), "position samples; items", items, "last mode", rows[-1]["mode"])


def separate_wire_record():
    path = ARCHIVE / "custom-gcs-fault/link-drop.tlog"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "cdd309434c88c7b91cc138771d037ea5d1bfa33ddf9faf298a43043b81507cae"
    reader = mavutil.mavlink_connection(str(path))
    reached, status, heartbeats, items = [], [], [], []
    try:
        while True:
            msg = reader.recv_match()
            if msg is None:
                break
            kind = msg.get_type()
            assert kind != "BAD_DATA"
            if (msg.get_srcSystem(), msg.get_srcComponent()) != (1, 1):
                continue
            if kind == "MISSION_ITEM_REACHED":
                reached.append(msg.seq)
            elif kind == "STATUSTEXT":
                status.append(msg.text)
            elif kind == "HEARTBEAT":
                heartbeats.append((msg.custom_mode, bool(msg.base_mode & 128)))
            elif kind == "MISSION_ITEM_INT":
                items.append((msg.seq, msg.command))
    finally:
        reader.close()
    assert items == [(0, 16), (1, 22), (2, 16), (3, 16), (4, 20)] and reached == [1, 2, 3, 4]
    assert "Disarming motors" in status and "Battery Failsafe" not in status
    assert [key for key, _ in groupby(heartbeats)] == [(0, False), (0, True), (3, True), (3, False)]
    print("Separate upload-interruption recording: five returned items, four reached, disarmed in AUTO")


if __name__ == "__main__":
    if sys.flags.optimize:
        raise ValueError("Keep assertions enabled")
    for name, expected in FILES.items():
        assert hashlib.sha256((ARCHIVE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == expected
    assert mission_source("run_flight.py") == mission_source("run_failsafes.py")
    history("baseline", *list(FILES)[:2])
    history("repeat", *list(FILES)[2:4])
    history("battery", *list(FILES)[4:])
    separate_wire_record()
