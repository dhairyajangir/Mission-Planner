"""Compare a failed mode ACK with the later display warning on private loopback."""
from contextlib import ExitStack
import json
from pathlib import Path
import select
import socket
import time

from pymavlink.dialects.v20 import ardupilotmega as mav

OUT = Path("/evidence")
LOITER = 5
WARNING = b"Mode change to LOITER failed"


def run():
    assert socket.if_nameindex() == [(1, "lo")]
    decoder, vehicle = mav.MAVLink(None), mav.MAVLink(None)
    vehicle.robust_parsing = True
    synthetic = mav.MAVLink(None, srcSystem=1, srcComponent=1)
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

        def inject(name, reply):
            frame = reply.pack(synthetic)
            synthetic.seq = (synthetic.seq + 1) % 256
            stock.sendall(frame)
            files["to-stock"].write(frame)
            (OUT / f"{name}.bin").write_bytes(frame)
            note(name)

        withheld = []
        ack = None
        warning = False
        while True:
            readable, _, _ = select.select([stock, sim], [], [], 0.1)
            if sim in readable:
                data = sim.recv(65536)
                if not data:
                    break
                for msg in vehicle.parse_buffer(data) or ():
                    if msg.get_type() == "HEARTBEAT" and (msg.get_srcSystem(), msg.get_srcComponent()) == (1, 1):
                        assert not (msg.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED)
                        assert msg.custom_mode == 0
                files["from-simulator"].write(data)
                stock.sendall(data)
                files["to-stock"].write(data)
            if stock in readable:
                data = stock.recv(65536)
                if not data:
                    break
                files["from-stock"].write(data)
                for msg in decoder.parse_buffer(data) or ():
                    if msg.get_type() == "COMMAND_LONG" and msg.command == mav.MAV_CMD_DO_SET_MODE:
                        assert not withheld and (msg.target_system, msg.target_component) == (1, 1)
                        assert (msg.param1, msg.param2) == (1, LOITER)
                        ack = synthetic.command_ack_encode(msg.command, mav.MAV_RESULT_FAILED, 0, 0,
                                                           msg.get_srcSystem(), msg.get_srcComponent())
                    elif msg.get_type() == "SET_MODE":
                        assert 1 <= len(withheld) <= 2 and msg.target_system == 1
                        assert (msg.base_mode, msg.custom_mode) == (1, LOITER)
                    else:
                        frame = msg.get_msgbuf()
                        sim.sendall(frame)
                        files["to-simulator"].write(frame)
                        continue
                    withheld.append(msg.get_type())
                    note("withheld", message=msg.get_type())
            if len(withheld) == 3 and ack is not None and not vehicle.buf_len():
                inject("failed-ack", ack)
                ack = None
            if len(withheld) == 3 and ack is None and not warning and not vehicle.buf_len() and (OUT / "show-warning").is_file():
                inject("warning", synthetic.statustext_encode(mav.MAV_SEVERITY_WARNING, WARNING))
                warning = True
        note("disconnected", withheld=len(withheld), warning=warning)


if __name__ == "__main__":
    run()
