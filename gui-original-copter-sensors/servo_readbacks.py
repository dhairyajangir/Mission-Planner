"""Check the displayed servo positions and configuration in the retained SETUP session."""
from collections import Counter
from datetime import datetime
import gzip
from hashlib import sha256
from pathlib import Path
import re
import runpy
import struct

ROOT = Path(__file__).resolve().parents[1]
SESSION = ROOT / "gui-original-copter-sensors/sensors-FjBlM50a"


def verify():
    digest = sha256((SESSION / "servo-output.png").read_bytes()).hexdigest()
    assert digest == "b43aefda931d8808447516a3149b0408f2afb8c5dd48933913099f7cd775719d"
    assert "Open MissionPlanner.GCSViews.ConfigurationView.ConfigRadioOutput Servo Output" in (SESSION / "release.log").read_text()
    actions = re.findall(r"^(\S+Z): click \([^)]+\) label ([\w-]+)$", (SESSION / "observation.log").read_text(), re.M)
    index = [label for _, label in actions].index("servo-output")
    assert actions[index + 1][1] == "hardware-id"
    start, end = (int(datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()) * 1_000_000 for t, _ in actions[index:index + 2])
    assert end - start == 30_000_000

    expected = {}
    for channel in range(1, 17):
        function = 32 + channel if channel <= 4 else 0
        for field, value in (("FUNCTION", function), ("REVERSED", 0), ("MIN", 1100), ("TRIM", 1500), ("MAX", 1900)):
            expected[f"SERVO{channel}_{field}"] = value
    seen = {}
    counts = Counter()
    decoder = runpy.run_path(str(ROOT / "gui-original-copter-adsb-display/verify.py"))
    mav = decoder["mavlink"]
    recording, = SESSION.glob("*.tlog.gz")
    for stamp, system, component, kind, body in decoder["records"](gzip.decompress(recording.read_bytes())):
        if (system, component) != (1, 1):
            continue
        if kind == mav.MAVLINK_MSG_ID_PARAM_VALUE and stamp < start:
            value, _, _, raw_name, _ = struct.unpack("<fHH16sB", body.ljust(25, b"\0"))
            name = raw_name.rstrip(b"\0").decode()
            if name in expected:
                assert value == expected[name], name
                seen[name] = value
        if not start <= stamp < end:
            continue
        if kind == mav.MAVLINK_MSG_ID_SERVO_OUTPUT_RAW:
            # Port byte separates the base eight PWM fields from eight MAVLink 2 extensions.
            decoded = struct.unpack("<I8HB8H", body.ljust(37, b"\0"))
            assert decoded[9] == 0 and decoded[1:9] + decoded[10:] == (1000,) * 4 + (0,) * 12
            counts["samples"] += 1
        elif kind == mav.MAVLINK_MSG_ID_HEARTBEAT:
            assert not body[6] & mav.MAV_MODE_FLAG_SAFETY_ARMED
            counts["disarmed"] += 1
    assert seen == expected, expected.keys() - seen.keys()
    assert counts == {"samples": 60, "disarmed": 30}
    print("Matched 16 displayed positions in 60 reports, 80 configuration fields and 30 disarmed heartbeats.")


if __name__ == "__main__":
    verify()
