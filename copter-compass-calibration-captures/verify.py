"""Compare the stock Compass screen with its archived simulator telemetry."""
from collections import Counter
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import struct


ROOT = Path(__file__).resolve().parents[1]
SESSION = ROOT / "gui-original-copter-sensors/sensors-FjBlM50a"
DEVICE_IDS = (97539, 131874, 263178, 97283, 97795, 98051)


def verify():
    image = SESSION / "compass.png"
    assert hashlib.sha256(image.read_bytes()).hexdigest() == "1a1e2d725dde6d8ee4e42a90f5837771a4a3fc010e0933bbf9235c4fef299ea0"
    assert "Open MissionPlanner.GCSViews.ConfigurationView.ConfigHWCompass2 Compass" in (SESSION / "release.log").read_text(encoding="utf8")
    tree = (SESSION / "windows-compass.txt").read_text()
    labels = ["Start", "Accept", "Cancel", "Onboard Mag Calibration", "Compass Priority"]
    for slot in range(1, 4):
        labels.extend([f"Mag {slot}", f"Use Compass {slot}"])
    assert all(f'"{label}"' in tree for label in labels)

    actions = re.findall(r"^(\S+Z): click \([^)]+\) label ([\w-]+)$", (SESSION / "observation.log").read_text(), re.M)
    index = [label for _, label in actions].index("compass")
    assert actions[index + 1][1] == "radio-input"
    start, end = (int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()) * 1_000_000
                  for ts, _ in actions[index:index + 2])
    assert end - start == 20_000_000

    # Compare the independently read parameter snapshot to the inspected screen.
    expected = {f"COMPASS_DEV_ID{n if n > 1 else ''}": value for n, value in enumerate((*DEVICE_IDS, 0, 0), 1)}
    expected.update({f"COMPASS_PRIO{n}_ID": value for n, value in enumerate(DEVICE_IDS[:3], 1)})
    expected.update({"COMPASS_USE": 1, "COMPASS_USE2": 1, "COMPASS_USE3": 1, "COMPASS_LEARN": 0,
                     "COMPASS_EXTERNAL": 1, "COMPASS_EXTERN2": 0, "COMPASS_EXTERN3": 0})
    seen = {}
    outgoing = Counter()
    page_commands = Counter()
    disarmed = 0
    decoder = runpy.run_path(str(ROOT / "gui-original-copter-adsb-display/verify.py"))
    mav = decoder["mavlink"]
    mag_commands = {mav.MAV_CMD_DO_START_MAG_CAL, mav.MAV_CMD_DO_ACCEPT_MAG_CAL, mav.MAV_CMD_DO_CANCEL_MAG_CAL}
    recording, = SESSION.glob("*.tlog.gz")
    for stamp, system, component, kind, body in decoder["records"](gzip.decompress(recording.read_bytes())):
        assert kind not in {mav.MAVLINK_MSG_ID_MAG_CAL_PROGRESS, mav.MAVLINK_MSG_ID_MAG_CAL_REPORT}
        page_open = start <= stamp < end
        if (system, component, kind) == (1, 1, mav.MAVLINK_MSG_ID_PARAM_VALUE) and stamp < start:
            value, _, _, name, _ = struct.unpack("<fHH16sB", body.ljust(25, b"\x00"))
            name = name.rstrip(b"\x00").decode("ascii")
            if name in expected:
                assert value == expected[name], (name, value)
                seen[name] = value
        if kind in {mav.MAVLINK_MSG_ID_COMMAND_LONG, mav.MAVLINK_MSG_ID_COMMAND_INT}:
            command = int.from_bytes(body[28:30], "little")
            assert command not in mag_commands
            if page_open and system == 255:
                page_commands[command] += 1
        if page_open:
            if system == 255:
                outgoing[kind] += 1
            elif (system, component, kind) == (1, 1, mav.MAVLINK_MSG_ID_HEARTBEAT):
                assert not body[6] & mav.MAV_MODE_FLAG_SAFETY_ARMED
                disarmed += 1
    assert seen == expected
    assert disarmed == 20 and outgoing == {0: 20, 76: 4, 66: 2, 111: 2}
    assert set(page_commands) <= {mav.MAV_CMD_REQUEST_MESSAGE, mav.MAV_CMD_SET_MESSAGE_INTERVAL}
    return {"displayed_device_ids": list(DEVICE_IDS), "matched_pre_page_parameters": len(seen),
            "page_disarmed_heartbeats": disarmed, "onboard_mag_progress_or_reports_in_session": 0,
            "onboard_mag_start_accept_cancel_commands_in_session": 0}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
