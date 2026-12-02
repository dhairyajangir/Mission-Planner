"""Prepare typed fence reads for the second, private SITL telemetry port."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

peer = mav.MAVLink(None, srcSystem=252, srcComponent=191)
requests = [
    ("list", peer.mission_request_list_encode(1, 1, mav.MAV_MISSION_TYPE_FENCE)),
    *[(f"item{i}", peer.mission_request_int_encode(1, 1, i, mav.MAV_MISSION_TYPE_FENCE))
      for i in range(4)],
    ("ack", peer.mission_ack_encode(1, 1, mav.MAV_MISSION_ACCEPTED, mav.MAV_MISSION_TYPE_FENCE)),
]
for name, frame in requests:
    (HERE / f"request-{name}.bin").write_bytes(frame.pack(peer))
    peer.seq += 1
