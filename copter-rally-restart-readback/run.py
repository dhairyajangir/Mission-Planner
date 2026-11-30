"""Read two archived rally points after booting an isolated storage copy."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

ROOT = Path("/mnt/e/DroneProject/The Drone Project/mission-planner-rea-upload")
EVIDENCE = ROOT / "sitl-evidence"
SOURCE = EVIDENCE / "archive-fence-rally-rejection"
FIRMWARE = EVIDENCE / "archive-built/arducopter"
RALLY_TYPE = 2
FIELDS = ("seq", "frame", "command", "current", "autocontinue", "param1",
          "param2", "param3", "param4", "x", "y", "z", "mission_type")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wait_for(connection, kind, predicate, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        msg = connection.recv_match(type=kind, blocking=True, timeout=0.5)
        if msg and msg.get_srcSystem() == 1 and msg.get_srcComponent() == 1 and predicate(msg):
            return msg
    raise TimeoutError(kind)


def run(out):
    out.mkdir()
    interfaces = [name for _, name in socket.if_nameindex()]
    if interfaces != ["lo"]:
        raise RuntimeError(f"Expected isolated loopback, found {interfaces}")
    os.environ["MAVLINK20"] = "1"
    sys.path.insert(0, str(EVIDENCE / "python"))
    from pymavlink import mavutil

    previous = json.loads((SOURCE / "results.json").read_text())
    expected = previous["checks"]["rally_rejection"]["readback"]
    assert len(expected) == 2
    source = SOURCE / "eeprom.bin"
    storage = out / "eeprom.bin"
    shutil.copyfile(source, storage)
    result = {
        "interfaces": interfaces,
        "binary_sha256": digest(FIRMWARE),
        "archive_results_sha256": digest(SOURCE / "results.json"),
        "archive_eeprom_sha256": digest(source),
        "input_eeprom_sha256": digest(storage),
        "transmitted_messages": [],
    }
    assert result["binary_sha256"] == previous["binary_sha256"]
    assert result["archive_eeprom_sha256"] == result["input_eeprom_sha256"]
    connection = None
    with ((out / "sitl.log").open("wb") as log,
          (out / "downlink.bin").open("wb", buffering=0) as downlink,
          (out / "uplink.bin").open("wb", buffering=0) as uplink):
        process = subprocess.Popen(
            [str(FIRMWARE), "-I", "78", "--model", "quad", "--home=-35.363261,149.165230,584,0"],
            cwd=out, stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 20
            while connection is None:
                if process.poll() is not None:
                    raise RuntimeError("SITL exited before connecting")
                try:
                    connection = mavutil.mavlink_connection(
                        "tcp:127.0.0.1:6540", source_system=255, source_component=190,
                    )
                except OSError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.25)
            connection.logfile_raw = downlink
            connection.mav.set_send_callback(lambda msg: uplink.write(msg.get_msgbuf()))
            hb = wait_for(connection, "HEARTBEAT", lambda msg: msg.autopilot == 3)
            assert not hb.base_mode & 128
            result["heartbeat"] = hb.to_dict()
            connection.mav.heartbeat_send(6, 8, 0, 0, 0)
            result["transmitted_messages"].append(["HEARTBEAT"])
            connection.mav.mission_request_list_send(1, 1, RALLY_TYPE)
            result["transmitted_messages"].append(["MISSION_REQUEST_LIST", RALLY_TYPE])
            count = wait_for(connection, "MISSION_COUNT", lambda msg: msg.mission_type == RALLY_TYPE)
            assert count.count == len(expected)
            result["count"] = count.to_dict()
            result["items"] = []
            for seq, want in enumerate(expected):
                connection.mav.mission_request_int_send(1, 1, seq, RALLY_TYPE)
                result["transmitted_messages"].append(["MISSION_REQUEST_INT", RALLY_TYPE, seq])
                msg = wait_for(connection, "MISSION_ITEM_INT",
                               lambda item: item.mission_type == RALLY_TYPE and item.seq == seq)
                received = {key: getattr(msg, key) for key in FIELDS}
                result["items"].append(received)
                assert (msg.seq, msg.x, msg.y, msg.z, msg.command, msg.param1) == (
                    want["seq"], want["lat"], want["lon"], want["alt"], want["command"], want["param1"],
                )
            connection.mav.mission_ack_send(1, 1, 0, RALLY_TYPE)
            result["transmitted_messages"].append(["MISSION_ACK", RALLY_TYPE, 0])
            hb = wait_for(connection, "HEARTBEAT", lambda msg: msg.autopilot == 3)
            assert not hb.base_mode & 128
            result["final_heartbeat"] = hb.to_dict()
        except Exception as exc:
            result["error"] = repr(exc)
            raise
        finally:
            if connection:
                connection.close()
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            result["post_eeprom_sha256"] = digest(storage)
            result["source_eeprom_sha256_after"] = digest(source)
            result["downlink_sha256"] = digest(out / "downlink.bin")
            result["uplink_sha256"] = digest(out / "uplink.bin")
            (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print("PASS Copter SITL returned both archived rally records after restart")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
