"""Check retained gui-original* telemetry files for onboard compass calibration traffic."""
import gzip
from pathlib import Path
import runpy


ROOT = Path(__file__).resolve().parents[1]


def verify():
    decoder = runpy.run_path(str(ROOT / "gui-original-copter-adsb-display/verify.py"))
    mav = decoder["mavlink"]
    commands = {mav.MAV_CMD_DO_START_MAG_CAL, mav.MAV_CMD_DO_ACCEPT_MAG_CAL, mav.MAV_CMD_DO_CANCEL_MAG_CAL}
    paths = sorted(ROOT.glob("gui-original*/**/*.tlog.gz"))
    total = 0
    for path in paths:
        count = 0
        for _, _, _, kind, body in decoder["records"](gzip.decompress(path.read_bytes())):
            count += 1
            if kind in (mav.MAVLINK_MSG_ID_MAG_CAL_PROGRESS, mav.MAVLINK_MSG_ID_MAG_CAL_REPORT):
                raise ValueError(f"Compass calibration message {kind} at record {count} in {path}")
            if kind in (mav.MAVLINK_MSG_ID_COMMAND_INT, mav.MAVLINK_MSG_ID_COMMAND_LONG):
                command = int.from_bytes(body[28:30], "little")
                if command in commands:
                    raise ValueError(f"Compass calibration command {command} at record {count} in {path}")
        total += count
        print(f"{path.relative_to(ROOT).as_posix()}  {count}")
    if (len(paths), total) != (43, 809807):
        raise ValueError(f"Archive inventory changed: {len(paths)} files, {total} records")
    print(f"{len(paths)} files, {total:,} records, zero onboard mag calibration start/accept/cancel or progress/report records.")


if __name__ == "__main__":
    verify()
