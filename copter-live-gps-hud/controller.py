"""Change one simulator-only GPS input on the private loopback fixture."""
import json
import os
from pathlib import Path
import socket
import time

OUT = Path("/evidence")
PARAM = b"SIM_GPS1_ENABLE"
os.environ["MAVLINK20"] = "1"

from pymavlink import mavutil


def wait_for(conn, kind, test, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        msg = conn.recv_match(blocking=True, timeout=0.5)
        if msg is None or msg.get_srcSystem() != 1 or msg.get_srcComponent() != 1:
            continue
        if msg.get_type() == "HEARTBEAT" and msg.base_mode & 128:
            raise RuntimeError("Simulator reported an armed heartbeat")
        if msg.get_type() == kind and test(msg):
            return msg
    raise TimeoutError(kind)


def expect_marker(conn, label):
    end = time.monotonic() + 140
    while time.monotonic() < end:
        if (OUT / label).exists():
            return
        msg = conn.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
        if msg and msg.get_srcSystem() == 1 and msg.base_mode & 128:
            raise RuntimeError("Simulator reported an armed heartbeat")
    raise TimeoutError(label)


def run():
    interfaces = [name for _, name in socket.if_nameindex()]
    assert interfaces == ["lo"]
    with ((OUT / "gps-controller.jsonl").open("x", buffering=1) as events,
          (OUT / "gps-controller-up.bin").open("xb", buffering=0) as uplink,
          (OUT / "gps-controller-down.bin").open("xb", buffering=0) as downlink):
        def note(event, **fields):
            print(json.dumps({"us": time.time_ns() // 1000, "event": event, **fields}), file=events)

        note("network", interfaces=interfaces)
        end = time.monotonic() + 45
        while True:
            try:
                conn = mavutil.mavlink_connection(
                    "tcp:127.0.0.1:5762", source_system=253, source_component=190,
                )
                break
            except OSError:
                if time.monotonic() >= end:
                    raise
                time.sleep(0.2)
        try:
            conn.logfile_raw = downlink
            conn.mav.set_send_callback(lambda msg: uplink.write(msg.get_msgbuf()))
            heartbeat = wait_for(conn, "HEARTBEAT", lambda msg: msg.autopilot == 3, 20)
            assert not heartbeat.base_mode & 128
            conn.mav.heartbeat_send(6, 8, 0, 0, 0)
            conn.mav.request_data_stream_send(1, 1, 2, 4, 1)

            def is_gps_parameter(msg):
                return msg.param_id == PARAM.decode()

            def fix(label, predicate, seconds):
                sample = wait_for(conn, "GPS_RAW_INT", lambda m: predicate(m.fix_type), seconds)
                note(label, fix_type=sample.fix_type, time_usec=sample.time_usec, satellites=sample.satellites_visible)
                (OUT / label).touch(exist_ok=False)

            conn.mav.param_request_read_send(1, 1, PARAM, -1)
            value = wait_for(conn, "PARAM_VALUE", is_gps_parameter, 10)
            assert value.param_value == 1.0
            note("original-value", value=value.param_value, type=value.param_type)
            fix("baseline", lambda value: value >= 3, 75)
            expect_marker(conn, "inject-loss")
            def change(label, new_value):
                conn.mav.param_set_send(1, 1, PARAM, new_value, value.param_type)
                changed = wait_for(conn, "PARAM_VALUE",
                                   lambda m: is_gps_parameter(m) and m.param_value == new_value, 12)
                note(label, value=changed.param_value)
            try:
                change("gps-disabled", 0)
                fix("loss", lambda value: value <= 1, 25)
                expect_marker(conn, "inject-restore")
            finally:
                change("gps-enabled", 1)
            fix("recovery", lambda value: value >= 3, 60)
            wait_for(conn, "HEARTBEAT", lambda msg: msg.autopilot == 3, 10)
            note("finished-disarmed")
        finally:
            conn.close()


if __name__ == "__main__":
    run()
