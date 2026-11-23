"""Check the stock Radio Calibration screenshot against its archived RC input."""
from collections import Counter
from datetime import datetime
import gzip
import hashlib
from pathlib import Path
import re
import runpy
import struct


ROOT = Path(__file__).resolve().parents[1]
SESSION = ROOT / "gui-original-copter-sensors/sensors-FjBlM50a"

# These values were legible in the inspected screenshot. The two vertical bars had no readable numbers.
SCREEN = {1: 1500, 4: 1500, 5: 1800, 6: 1000, 7: 1000, 8: 1800,
          9: 0, 10: 0, 11: 0, 12: 0, 13: 0, 14: 0, 15: 0, 16: 0}


def verify():
    screen_hash = hashlib.sha256((SESSION / "radio-input.png").read_bytes()).hexdigest()
    assert screen_hash == "c19ad2add32af000cb65a90416a62f52c70168f3c212062ffdc3d2aa6b7426b4"
    assert "Open MissionPlanner.GCSViews.ConfigurationView.ConfigRadioInput Radio Calibration" in (
        SESSION / "release.log").read_text(encoding="utf8")
    assert '"Calibrate Radio"' in (SESSION / "windows-radio-input.txt").read_text()
    actions = re.findall(r"^(\S+Z): click \([^)]+\) label ([\w-]+)$",
                         (SESSION / "observation.log").read_text(), re.M)
    index = [label for _, label in actions].index("radio-input")
    assert actions[index + 1][1] == "servo-output"
    start, end = [int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()) * 1_000_000
                  for ts, _ in actions[index:index + 2]]
    assert end - start == 20_000_000

    decoder = runpy.run_path(str(ROOT / "gui-original-copter-adsb-display/verify.py"))
    capture, = SESSION.glob("*.tlog.gz")
    outgoing, mappings = Counter(), {}
    settings = {}
    setting_times = []
    writes = []
    rc_samples = []
    disarmed = 0
    for stamp, system, component, kind, body in decoder["records"](gzip.decompress(capture.read_bytes())):
        vehicle = (system, component) == (1, 1)
        if stamp < start and vehicle and kind == 22:
            value, _, _, name, _ = struct.unpack("<fHH16sB", body.ljust(25, b"\0"))
            name = name.rstrip(b"\0").decode("ascii")
            if name.startswith("RCMAP_"):
                mappings[name] = value
            if re.fullmatch(r"RC([1-9]|1[0-6])_(MIN|MAX|TRIM|REVERSED)", name):
                assert name not in settings, name
                settings[name] = value
                setting_times.append(stamp)
        if system == 255 and kind == 23:  # PARAM_SET anywhere in the recording
            _, target, target_component, name, _ = struct.unpack("<fBB16sB", body.ljust(23, b"\0"))
            writes.append((stamp, target, target_component, name.rstrip(b"\0").decode("ascii")))
        assert system != 255 or kind != 323  # No PARAM_EXT_SET either.
        if not start <= stamp < end:
            continue
        if system == 255:
            outgoing[kind] += 1
        if vehicle and kind == 65:
            _, *channels, count, _ = struct.unpack("<I18HBB", body.ljust(42, b"\0"))
            assert count == 8 and channels[8:] == [0] * 10
            assert all(channels[n - 1] == pwm for n, pwm in SCREEN.items())
            for axis, setting in (("ROLL", "TRIM"), ("PITCH", "TRIM"), ("THROTTLE", "MIN"), ("YAW", "TRIM")):
                channel = int(mappings["RCMAP_" + axis])
                assert channels[channel - 1] == settings[f"RC{channel}_{setting}"], (stamp, axis)
            rc_samples.append(stamp)
        elif vehicle and kind == 0:
            assert not body[6] & 128
            disarmed += 1
    assert mappings == {"RCMAP_ROLL": 1, "RCMAP_PITCH": 2, "RCMAP_THROTTLE": 3, "RCMAP_YAW": 4}
    assert len(settings) == 64
    assert (min(setting_times), max(setting_times)) == (1795288102258745, 1795288102263232)
    for channel in range(1, 17):
        values = tuple(settings[f"RC{channel}_{key}"] for key in ("MIN", "MAX", "TRIM", "REVERSED"))
        assert values == ((1000, 2000, 1500, 0) if channel <= 8 else (1100, 1900, 1500, 0)), channel
    assert writes == [(1795288384237737, 1, 1, "BATT_VOLT_MULT")] and writes[0][0] > end
    assert outgoing == {0: 20, 66: 2, 111: 2} and disarmed == 20
    assert len(rc_samples) == 40
    assert (rc_samples[0] - start, rc_samples[-1] - start) == (303940, 19810444)
    print(f"{len(SCREEN)} visible readings matched {len(rc_samples)} RC_CHANNELS samples. "
          "All four mapped axes matched their recorded trim or minimum on every sample. "
          "All 64 pre-visit settings verified. The only PARAM_SET was for BATT_VOLT_MULT.")


if __name__ == "__main__":
    verify()
