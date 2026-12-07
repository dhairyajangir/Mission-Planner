"""Cross-check the stock Errors toggle with the archived firmware log and source."""
import hashlib
from pathlib import Path
import sys

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GUI = ROOT / "gui-original-copter-log-browser"
SOURCE = ROOT / "ardupilot-source/ardupilot-master/libraries"
LOG = ROOT / "sitl-evidence/nonempty-log-probe/downloaded.bin"

sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink import DFReader


def check_record():
    assert hashlib.sha256(LOG.read_bytes()).hexdigest() == (
        "80f2d22edb979b0e9fc219da3c2dbc3a0ff4b86a7d8611728276bc5732041d6d")
    reader = DFReader.DFReader_binary(str(LOG))
    selected = ["MAG", "ERR", "EV"]
    messages = [reader.recv_match(type=selected) for _ in range(4)]
    stamp = 2549813
    assert [(m.get_type(), m.TimeUS, m.I, m.Health) for m in messages[:3]] == [
        ("MAG", stamp, i, 1) for i in range(3)]
    err = messages[-1]
    assert (err.get_type(), err.TimeUS, err.Subsys, err.ECode) == ("ERR", stamp, 3, 0)
    events = []
    while True:
        event = reader.recv_match(type=selected)
        if event is None:
            break
        assert event.get_type() != "ERR"
        if event.get_type() == "EV":
            events.append((event.TimeUS, event.Id))
    assert events == [(4456550, 62), (5899306, 62), (20021988, 25)]

    declarations = (SOURCE / "AP_Logger/AP_Logger.h").read_text()
    assert all(token in declarations for token in (
        "COMPASS = 3,", "ERROR_RESOLVED  = 0,", "EKF_YAW_RESET = 62,", "SET_HOME = 25,"))
    compass = (SOURCE / "AP_Compass/AP_Compass.cpp").read_text()
    change = compass.index("if (new_healthy != old_healthy)")
    choose = compass.index("new_healthy ? LogErrorCode::ERROR_RESOLVED : LogErrorCode::UNHEALTHY", change)
    log_call = compass.index("Write_Error(LogErrorSubsystem::COMPASS, code)", choose)
    assert log_call - change < 350


def check_frame():
    with Image.open(GUI / "gps-alt-time.png") as frame:
        before = frame.convert("RGB")
    with Image.open(HERE / "hide-errors.png") as frame:
        after = frame.convert("RGB")
    assert hashlib.sha256(after.tobytes()).hexdigest() == (
        "27f6f322752a54621b3cbb243aaac6ada7b1b8796c5322981e89b466dc68c32a")
    assert before.size == after.size == (1280, 800)
    graph = ImageChops.difference(before, after).crop((0, 0, 1085, 500))
    assert graph.getbbox() == (93, 66, 189, 81)
    assert sum(n for n, rgb in graph.getcolors(1085 * 500) if rgb != (0, 0, 0)) == 805
    action_names = [line.split()[-1] for line in (GUI / "observation.log").read_text().splitlines()
                    if " click " in line]
    start = action_names.index("gps-alt-time")
    assert action_names[start:start + 4] == ["gps-alt-time", "hide-errors", "hide-events", "clean-time-graph"]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    check_record()
    check_frame()
    print("805 changed graph pixels at the compass caption; three contemporaneous healthy readings")
