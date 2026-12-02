"""Record ordinary stock parameter writes without letting them reach SITL."""
from contextlib import ExitStack
import json
from pathlib import Path
import select
import socket
import time

from pymavlink.dialects.v20 import ardupilotmega as mav

OUT = Path("/evidence")
PARAMETER = "BATT_CAPACITY"
VALUE = 3400


def run():
    assert socket.if_nameindex() == [(1, "lo")]
    stock_parser, vehicle = mav.MAVLink(None), mav.MAVLink(None)
    vehicle.robust_parsing = True
    with ExitStack() as stack:
        streams = {name: stack.enter_context((OUT / (name + ".bin")).open("xb", buffering=0))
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
        disarmed = False
        withheld = 0
        while True:
            readable, _, _ = select.select([stock, sim], [], [], 0.1)
            if sim in readable:
                data = sim.recv(65536)
                if not data:
                    break
                for msg in vehicle.parse_buffer(data) or ():
                    if msg.get_type() == "HEARTBEAT" and (msg.get_srcSystem(), msg.get_srcComponent()) == (1, 1):
                        disarmed = not (msg.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED)
                        assert disarmed
                streams["from-simulator"].write(data)
                stock.sendall(data)
                streams["to-stock"].write(data)
            if stock in readable:
                data = stock.recv(65536)
                if not data:
                    break
                streams["from-stock"].write(data)
                for msg in stock_parser.parse_buffer(data) or ():
                    kind = msg.get_type()
                    if kind == "PARAM_SET":
                        assert disarmed and msg.param_id == PARAMETER and msg.param_value == VALUE
                        assert (msg.target_system, msg.target_component) == (1, 1)
                        withheld += 1
                        note("withheld", attempt=withheld, param=msg.param_id, value=msg.param_value)
                        continue
                    assert kind != "PARAM_EXT_SET"
                    if kind == "COMMAND_LONG" and msg.command == mav.MAV_CMD_PREFLIGHT_STORAGE:
                        note("storage-withheld")
                        continue
                    if kind == "FILE_TRANSFER_PROTOCOL":
                        assert bytes(msg.payload)[2] not in range(6, 14)
                    frame = msg.get_msgbuf()
                    sim.sendall(frame)
                    streams["to-simulator"].write(frame)
        note("disconnected", withheld=withheld)


if __name__ == "__main__":
    run()
