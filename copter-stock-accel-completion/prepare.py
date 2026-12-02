"""Extract unchanged calibration replies from the retained successful SITL stream."""
import hashlib
from pathlib import Path
import sys

archive = Path(sys.argv[1])
dest = Path(__file__).resolve().parent
sys.path.insert(0, str(archive.parents[1] / "python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

raw = archive.read_bytes()
assert hashlib.sha256(raw).hexdigest() == "a5fea0976271fc2bdb2125b2b8d999169e6844f421628620fed2298614e09760"
decoder = mav.MAVLink(None)
decoder.robust_parsing = True
frames = [m for m in decoder.parse_buffer(raw) if (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)]
start, = [m for m in frames if m.get_type() == "COMMAND_ACK" and m.command == mav.MAV_CMD_PREFLIGHT_CALIBRATION]
assert start.result == mav.MAV_RESULT_ACCEPTED
after_start = frames[frames.index(start) + 1:]
prompts = {}
for msg in after_start:
    if msg.get_type() == "COMMAND_LONG" and msg.command == mav.MAV_CMD_ACCELCAL_VEHICLE_POS and 1 <= msg.param1 <= 6:
        prompts.setdefault(int(msg.param1), msg)
assert tuple(prompts) == (1, 2, 3, 4, 5, 6)
success, = [m for m in after_start if m.get_type() == "STATUSTEXT" and m.text == "Calibration successful"]
for name, frame in [("accepted", start), *[(str(i), m) for i, m in prompts.items()], ("success", success)]:
    (dest / f"reply-{name}.bin").write_bytes(frame.get_msgbuf())
