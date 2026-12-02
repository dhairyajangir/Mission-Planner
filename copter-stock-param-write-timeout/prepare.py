"""Prepare an independent read-only battery capacity request."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
sys.path.insert(0, str(root / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

peer = mav.MAVLink(None, srcSystem=252, srcComponent=191)
request = peer.param_request_read_encode(1, 1, b"BATT_CAPACITY", -1)
Path(__file__).with_name("request-capacity.bin").write_bytes(request.pack(peer))
