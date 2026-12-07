"""Verify the displayed switch slot and stale save caption in archived simulator data."""
from datetime import datetime
import gzip
from pathlib import Path
import re
import runpy
import struct

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "gui-original-mono-flight-modes-save-restore-20261122"
SCREENS = ("initial-modes", "slot-one-draft", "saved-land", "reopened-land",
           "restore-draft", "restored-save", "reopened-circle")


def check_display():
    regions = {}
    for stage in SCREENS:
        tree = (CAPTURE / f"windows-{stage}.txt").read_text()
        caption = "Save Modes" if stage in SCREENS[:2] else "Complete"
        assert all(f'"{label}"' in tree for label in (caption, "5: 1800", "Stabilize")), stage
        with Image.open(CAPTURE / f"{stage}.png") as frame:
            im = frame.convert("RGB")
        assert im.size == (1280, 800) and im.getpixel((450, 335)) == (0, 128, 0)
        regions[stage] = [im.crop(rect).tobytes() for rect in [
            (349, 162, 490, 197), (371, 324, 455, 345),  # Current mode/PWM, highlighted slot 6
            (371, 198, 450, 219), (392, 365, 455, 381),  # Slot 1 and save caption
        ]]
    assert all(regions[s][:2] == regions["initial-modes"][:2] for s in SCREENS)
    assert regions["reopened-land"][2] != regions["initial-modes"][2]
    assert regions["restore-draft"][2] == regions["initial-modes"][2]
    assert regions["restore-draft"][3] == regions["reopened-land"][3]
    assert regions["restore-draft"][3] != regions["initial-modes"][3]


def check_telemetry():
    records = runpy.run_path(str(ROOT / "gui-original-copter-adsb-display/verify.py"))["records"]
    events, inputs, modes = [], [], []
    for t, system, component, msg, body in records(gzip.decompress((CAPTURE / "session.tlog.gz").read_bytes())):
        if (system, component) == (1, 1) and msg == 65:
            inputs.append(int.from_bytes(body[12:14], "little"))  # chan5_raw
        if (system, component) == (1, 1) and msg == 0:
            modes.append((int.from_bytes(body[:4], "little"), body[6] & 128))
        if (system, component, msg) == (255, 190, 23):
            value, dest, target, field, _ = struct.unpack("<fBB16sB", body.ljust(23, b"\0"))
            assert (dest, target, field.rstrip(b"\0")) == (1, 1, b"FLTMODE1")
            events.append((t, msg, value))
        if (system, component, msg) == (1, 1, 22):
            value, _, _, field, _ = struct.unpack("<fHH16sB", body.ljust(25, b"\0"))
            if field.rstrip(b"\0") == b"FLTMODE1":
                events.append((t, msg, value))
    assert len(inputs) == 1501 and set(inputs) == {1800}
    assert len(modes) == 754 and set(modes) == {(0, 0)}
    assert [(msg, value) for _, msg, value in events] == [(22, 7), (23, 9), (22, 9), (23, 7), (22, 7)]
    assert [events[i+1][0] - events[i][0] for i in (1, 3)] == [4709, 5916]
    timeline = (CAPTURE / "observation.log").read_text()
    actions = {name: int(datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()) * 1000000
               for stamp, name in re.findall(r"(?m)^(\S+Z): click \([^)]*\) label (\S+)$", timeline)}
    for i, name in [(1, "saved-land"), (3, "restored-save")]:
        assert actions[name] <= events[i][0] < actions[name] + 1000000
    assert events[2][0] < actions["restore-draft"] < actions["restored-save"] <= events[3][0]


if __name__ == "__main__":
    check_display()
    check_telemetry()
    print("Seven screen comparisons, 1,501 radio input samples and 754 vehicle heartbeats matched. "
          "The restore draft displayed Complete before its parameter write.")
