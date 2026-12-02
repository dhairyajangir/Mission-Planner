"""Read the archived Copter battery parameters after booting copied storage."""
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

REPO = Path("/mnt/e/DroneProject/The Drone Project/mission-planner-rea-upload")
ARCHIVE = REPO / "sitl-evidence"
SOURCE = ARCHIVE / "archive-copter-battery-failsafe"
FIRMWARE = ARCHIVE / "archive-built/arducopter"
PARAMETERS = ("BATT_LOW_VOLT", "BATT_LOW_TIMER", "BATT_FS_LOW_ACT")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expect(connection, kind, predicate):
    end = time.monotonic() + 12
    while time.monotonic() < end:
        msg = connection.recv_match(type=kind, blocking=True, timeout=0.5)
        if msg is not None and msg.get_srcSystem() == msg.get_srcComponent() == 1 and predicate(msg):
            return msg
    raise TimeoutError(kind)


def observation(root, label, seeded, mavutil):
    out = root / label
    out.mkdir()
    storage = out / "eeprom.bin"
    if seeded:
        shutil.copyfile(SOURCE / "eeprom.bin", storage)
    result = {"input_eeprom_sha256": sha(storage) if seeded else None, "params": {}}
    with ExitStack() as stack:
        log = stack.enter_context((out / "sitl.log").open("wb"))
        downlink = stack.enter_context((out / "downlink.bin").open("wb", buffering=0))
        uplink = stack.enter_context((out / "uplink.bin").open("wb", buffering=0))
        process = subprocess.Popen(
            [str(FIRMWARE), "-I", "78", "--model", "quad", "--home=-35.363261,149.165230,584,0"],
            cwd=out, stdout=log, stderr=subprocess.STDOUT,
        )
        conn = None
        try:
            until = time.monotonic() + 15
            while conn is None:
                if process.poll() is not None:
                    raise RuntimeError("Simulator exited before accepting the loopback connection")
                try:
                    conn = mavutil.mavlink_connection(
                        "tcp:127.0.0.1:6540", source_system=253, source_component=190,
                    )
                except OSError:
                    if time.monotonic() >= until:
                        raise
                    time.sleep(0.25)
            conn.logfile_raw = downlink
            conn.mav.set_send_callback(lambda msg: uplink.write(msg.get_msgbuf()))
            hb = expect(conn, "HEARTBEAT", lambda msg: msg.autopilot == 3)
            assert not hb.base_mode & 128
            result["initial_heartbeat"] = hb.to_dict()
            conn.mav.heartbeat_send(6, 8, 0, 0, 0)
            for name in PARAMETERS:
                conn.mav.param_request_read_send(1, 1, name.encode("ascii"), -1)
                msg = expect(conn, "PARAM_VALUE", lambda m: m.param_id == name)
                result["params"][name] = msg.to_dict()
            hb = expect(conn, "HEARTBEAT", lambda msg: msg.autopilot == 3)
            assert not hb.base_mode & 128
            result["final_heartbeat"] = hb.to_dict()
        except Exception as exc:
            result["error"] = repr(exc)
            raise
        finally:
            if conn is not None:
                conn.close()
            process.terminate()
            process.wait(timeout=10)
            result["post_eeprom_sha256"] = sha(storage) if storage.is_file() else None
            for direction in ("uplink", "downlink"):
                result[direction + "_sha256"] = sha(out / (direction + ".bin"))
            (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return {name: msg["param_value"] for name, msg in result["params"].items()}


def run(out):
    out.mkdir()
    interfaces = [name for _, name in socket.if_nameindex()]
    assert interfaces == ["lo"]
    os.environ["MAVLINK20"] = "1"
    sys.path.insert(0, str(ARCHIVE / "python"))
    from pymavlink import mavutil

    original = json.loads((SOURCE / "results.json").read_text())
    firmware = sha(FIRMWARE)
    source_before = sha(SOURCE / "eeprom.bin")
    assert firmware == original["binary_sha256"]
    fresh = observation(out, "fresh", False, mavutil)
    seeded = observation(out, "seeded", True, mavutil)
    expected = dict(original["checks"]["configuration"]["values"])
    expected["BATT_LOW_VOLT"] = original["checks"]["raise_threshold"]["confirmed_v"]
    report = {
        "interfaces": interfaces, "binary_sha256": firmware,
        "archive_report_sha256": sha(SOURCE / "results.json"),
        "archive_seed_sha256": source_before, "archive_seed_sha256_after": sha(SOURCE / "eeprom.bin"),
        "fresh": fresh, "seeded": seeded, "expected": {name: expected[name] for name in PARAMETERS},
    }
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    assert report["archive_seed_sha256_after"] == source_before
    assert seeded == report["expected"] and all(fresh[name] != seeded[name] for name in PARAMETERS)
    print("PASS Copter recovered the prior non-default values from copied storage")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
