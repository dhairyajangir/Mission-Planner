"""Compare the archived startup HUD with the later SERIAL1 battery sample."""
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import re
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mavlink


def verify():
    with Image.open(HERE / "startup.png") as image:
        hud = image.convert("RGB")
    # Reviewed pixels containing "Bat1 12.60v 0.0 A".
    battery = hud.crop((90, 352, 222, 371))
    if sha256(battery.tobytes()).hexdigest() != "7e404f041adc5f4b76129f2aa4a983172fe109373d2740575851fe53957ae7e7":
        raise ValueError("The reviewed HUD battery reading changed")

    raw = (HERE / "serial1-1.bin").read_bytes()
    if sha256(raw).hexdigest() != "0740b319f65f33202811a00f5b2c71fed002a03d1279ab7ddb1f4517e98e2788":
        raise ValueError("The SERIAL1 recording changed")
    frames = mavlink.MAVLink(None).parse_buffer(raw)
    samples = [(m.get_srcSystem(), m.get_srcComponent(), m.voltage_battery, m.current_battery)
               for m in frames if m.get_type() == "SYS_STATUS"]
    if samples != [(1, 1, 12600, 0)]:
        raise ValueError(f"Unexpected SERIAL1 status samples: {samples}")

    gui = (HERE / "observation.log").read_text()
    observer = (HERE / "observer.log").read_text()
    setup = re.search(r"^(\S+)Z: click \(207,116\) label setup$", gui, re.M)
    started = re.search(r"^Begin read-only SERIAL1 observer: (\S+)Z$", observer, re.M)
    if not (setup and started):
        raise ValueError("Missing GUI or observer time")
    gap = datetime.fromisoformat(started[1]) - datetime.fromisoformat(setup[1])
    if gap.total_seconds() != 312:
        raise ValueError(f"Unexpected interval between SETUP and observer start: {gap}")
    capture = (HERE / "capture.sh").read_text()
    if capture.index("snapshot startup") > capture.index("label %s"):
        raise ValueError("The startup capture must precede the navigation log")
    print("HUD 12.60 V / 0.0 A. Later SERIAL1 SYS_STATUS 12600 mV / 0 cA from 1/1.")
    print("Observer started 312 seconds after the first SETUP click, which followed the HUD capture.")


if __name__ == "__main__":
    verify()
