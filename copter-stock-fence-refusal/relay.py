"""Emulate a typed fence upload rejection while isolating simulator storage."""
from contextlib import ExitStack
import json
from pathlib import Path
import select
import socket
import time

from pymavlink.dialects.v20 import ardupilotmega as mav

OUT = Path("/evidence")
FENCE = mav.MAV_MISSION_TYPE_FENCE


def bridge():
    assert socket.if_nameindex() == [(1, "lo")]
    decoder, vehicle = mav.MAVLink(None), mav.MAVLink(None)
    vehicle.robust_parsing = True
    synthetic = mav.MAVLink(None, srcSystem=1, srcComponent=1)
    with ExitStack() as stack:
        streams = {name: stack.enter_context((OUT / (name + ".bin")).open("xb", buffering=0))
                   for name in ("from-stock", "to-simulator", "from-simulator", "to-stock", "replies")}
        events = stack.enter_context((OUT / "relay-events.jsonl").open("x", buffering=1))

        def note(event, **data):
            print(json.dumps({"us": time.time_ns() // 1000, "event": event, **data}), file=events)

        listener = stack.enter_context(socket.socket())
        listener.bind(("127.0.0.1", 5770))
        listener.listen(1)
        note("listening", interfaces=["lo"])
        stock, peer = listener.accept()
        stack.enter_context(stock)
        sim = stack.enter_context(socket.create_connection(("127.0.0.1", 5760), timeout=10))
        sim.settimeout(None)
        note("connected", peer=peer[0])
        seq = None
        items = {}
        pending = []
        disarmed = False
        blocked = {"MISSION_COUNT", "MISSION_ITEM_INT", "MISSION_ITEM", "MISSION_CLEAR_ALL",
                   "MISSION_WRITE_PARTIAL_LIST", "MISSION_SET_CURRENT", "FENCE_POINT", "PARAM_SET", "SET_MODE"}

        while True:
            readable, _, _ = select.select([stock, sim], [], [], 0.05)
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
                for msg in decoder.parse_buffer(data) or ():
                    kind = msg.get_type()
                    frame = msg.get_msgbuf()
                    if kind not in blocked:
                        if kind == "FILE_TRANSFER_PROTOCOL":
                            assert bytes(msg.payload)[2] not in range(6, 14)
                        sim.sendall(frame)
                        streams["to-simulator"].write(frame)
                        continue
                    assert disarmed and getattr(msg, "mission_type", None) == FENCE
                    target = (msg.get_srcSystem(), msg.get_srcComponent())
                    assert target == (255, 190)
                    if kind == "MISSION_COUNT":
                        assert seq is None and msg.count == 4
                        seq = 0
                        note("withheld-count", count=msg.count)
                    elif kind == "MISSION_ITEM_INT":
                        if msg.seq in items:
                            assert msg.to_dict() == items[msg.seq]
                            note("withheld-duplicate", seq=msg.seq)
                            continue
                        assert msg.seq == seq and 0 <= seq < 4
                        items[seq] = msg.to_dict()
                        note("withheld-item", seq=seq, command=msg.command, param1=msg.param1)
                        seq += 1
                    else:
                        raise AssertionError(f"Unexpected write {kind}")
                    if seq < 4:
                        request = synthetic.mission_request_int_encode if seq == 0 else synthetic.mission_request_encode
                        pending.append((request(*target, seq, FENCE),
                                        "request-item", {"seq": seq}))
                    else:
                        pending.append((synthetic.mission_ack_encode(*target, mav.MAV_MISSION_DENIED, FENCE),
                                        "denied", {"result": mav.MAV_MISSION_DENIED}))
            if pending and not vehicle.buf_len():
                for reply, event, details in pending:
                    frame = reply.pack(synthetic)
                    synthetic.seq = (synthetic.seq + 1) % 256
                    stock.sendall(frame)
                    streams["to-stock"].write(frame)
                    streams["replies"].write(frame)
                    note(event, **details)
                pending.clear()
        note("disconnected", items=seq)


if __name__ == "__main__":
    bridge()
