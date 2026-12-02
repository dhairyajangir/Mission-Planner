"""Replay archived calibration prompts without sending calibration controls to the simulator."""
from contextlib import ExitStack
import json
from pathlib import Path
import select
import socket
import time

from pymavlink.dialects.v20 import ardupilotmega as mav

OUT = Path("/evidence")
REPLIES = Path("/tmp/fixture")


def run():
    assert socket.if_nameindex() == [(1, "lo")]
    uplink_parser, vehicle_parser = mav.MAVLink(None), mav.MAVLink(None)
    vehicle_parser.robust_parsing = True
    with ExitStack() as stack:
        files = {name: stack.enter_context((OUT / (name + ".bin")).open("xb", buffering=0))
                 for name in ("from-stock", "to-simulator", "from-simulator", "to-stock")}
        events = stack.enter_context((OUT / "relay-events.jsonl").open("x", buffering=1))

        def note(event, **values):
            print(json.dumps({"event": event, "us": time.time_ns() // 1000, **values}), file=events)

        listener = stack.enter_context(socket.socket())
        listener.bind(("127.0.0.1", 5770))
        listener.listen(1)
        note("listening", interfaces=["lo"])
        stock, peer = listener.accept()
        stack.enter_context(stock)
        sim = stack.enter_context(socket.create_connection(("127.0.0.1", 5760), timeout=10))
        sim.settimeout(None)
        note("connected", peer=peer[0])
        position = None
        pending = []
        disarmed = False
        due = 0.0
        while True:
            readable, _, _ = select.select([stock, sim], [], [], 0.1)
            if sim in readable:
                data = sim.recv(65536)
                if not data:
                    break
                for msg in vehicle_parser.parse_buffer(data) or ():
                    if msg.get_type() == "HEARTBEAT" and (msg.get_srcSystem(), msg.get_srcComponent()) == (1, 1):
                        disarmed = not (msg.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED)
                        assert disarmed
                files["from-simulator"].write(data)
                stock.sendall(data)
                files["to-stock"].write(data)
            if stock in readable:
                data = stock.recv(65536)
                if not data:
                    break
                files["from-stock"].write(data)
                for msg in uplink_parser.parse_buffer(data) or ():
                    if msg.get_type() == "COMMAND_LONG" and msg.command == mav.MAV_CMD_PREFLIGHT_CALIBRATION:
                        assert disarmed and position is None and msg.param5 == 1
                        assert (msg.target_system, msg.target_component) == (1, 1)
                        note("start-withheld", command=msg.command)
                        position = 1
                        pending = ["accepted", "1"]
                        due = time.monotonic() + 0.6
                    elif msg.get_type() == "COMMAND_LONG" and msg.command == mav.MAV_CMD_ACCELCAL_VEHICLE_POS:
                        assert disarmed and not pending and 1 <= position <= 6 and msg.param1 == position
                        note("confirmation-withheld", position=position)
                        position += 1
                        pending = [str(position) if position <= 6 else "success"]
                        due = time.monotonic() + 0.25
                    else:
                        frame = msg.get_msgbuf()
                        sim.sendall(frame)
                        files["to-simulator"].write(frame)
            if pending and disarmed and not vehicle_parser.buf_len() and time.monotonic() >= due:
                for name in pending:
                    data = (REPLIES / f"reply-{name}.bin").read_bytes()
                    stock.sendall(data)
                    files["to-stock"].write(data)
                    note("reply-replayed", name=name)
                pending.clear()
        note("disconnected", next_position=position)


if __name__ == "__main__":
    run()
