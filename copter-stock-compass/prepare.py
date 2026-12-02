"""Derive replay frames and a current Copter profile from retained observations."""
import gzip
import json
from pathlib import Path
import runpy
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = Path("/mnt/e/DroneProject/The Drone Project/mission-planner-rea-upload")
MAIN = HERE.parent


def main():
    previous = runpy.run_path(str(ROOT / "copter-compass-report-replay/verify.py"))
    reports, progress = previous["report_inputs"]()
    frames = {
        "progress": progress.to_dict(),
        "failed": reports["case-2-status-10-id-0"][0].to_dict(),
        "successful": reports["case-2-status-4-id-0"][0].to_dict(),
    }
    (HERE / "reports.json").write_text(json.dumps(frames, indent=2) + "\n")

    from pymavlink.dialects.v20 import ardupilotmega
    from pymavlink.mavftp import MAVFTP

    sys.path.insert(0, str(MAIN / "copter-rally-restart-readback"))
    reader = runpy.run_path(str(MAIN / "copter-rally-restart-readback/verify_plan.py"))["tlog_records"]
    trace = MAIN / "copter-param-persistence/stock/vehicle-1.tlog.gz"
    packed = bytearray()
    for _, msg in reader(gzip.decompress(trace.read_bytes()), ardupilotmega):
        if msg.get_type() != "FILE_TRANSFER_PROTOCOL" or msg.get_srcSystem() != 1:
            continue
        payload = bytes(msg.payload)
        _, _, op, length, request, _, _, offset = struct.unpack_from("<HBBBBBBI", payload)
        if (op, request) == (128, 15):
            assert len(packed) == offset
            packed += payload[12:12 + length]
    names = MAVFTP.ftp_param_decode(bytes(packed)).params
    mapping = {1: 2, 2: 4, 3: 6, 4: 9}
    params = [{"name": name.decode(), "value": value, "type": mapping[ptype]} for name, value, ptype in names]
    assert len(params) == 1431
    (HERE / "params.json").write_text(json.dumps({"params": params}, indent=2) + "\n")


if __name__ == "__main__":
    main()
