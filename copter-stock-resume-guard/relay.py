"""Isolate the stock Resume Mission rewrite at the first proposed item."""
from contextlib import ExitStack
import json
from pathlib import Path
import select
import socket
import time

from pymavlink.dialects.v20 import ardupilotmega as mav

OUT = Path("/evidence")
MISSION = mav.MAV_MISSION_TYPE_MISSION
BLOCKED = {"SET_MODE", "MISSION_COUNT", "MISSION_ITEM", "MISSION_ITEM_INT", "MISSION_CLEAR_ALL",
           "MISSION_SET_CURRENT", "MISSION_WRITE_PARTIAL_LIST", "PARAM_SET", "PARAM_EXT_SET"}
READ_COMMANDS = {mav.MAV_CMD_REQUEST_MESSAGE, mav.MAV_CMD_SET_MESSAGE_INTERVAL,
                 mav.MAV_CMD_DO_SEND_BANNER, mav.MAV_CMD_REQUEST_AUTOPILOT_CAPABILITIES}


def run():
    assert socket.if_nameindex() == [(1, "lo")]
    gcs, vehicle = mav.MAVLink(None), mav.MAVLink(None)
    vehicle.robust_parsing = True
    fixture = mav.MAVLink(None, srcSystem=1, srcComponent=1)
    with ExitStack() as stack:
        raw = {name: stack.enter_context((OUT / (name + ".bin")).open("xb", buffering=0))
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
        disarmed = False
        stage = 0
        responses = []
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
                raw["from-simulator"].write(data)
                stock.sendall(data)
                raw["to-stock"].write(data)
            if stock in readable:
                data = stock.recv(65536)
                if not data:
                    break
                raw["from-stock"].write(data)
                for msg in gcs.parse_buffer(data) or ():
                    kind = msg.get_type()
                    if kind in ("COMMAND_LONG", "COMMAND_INT"):
                        assert msg.command in READ_COMMANDS
                    if kind == "FILE_TRANSFER_PROTOCOL":
                        assert bytes(msg.payload)[2] not in range(6, 14)
                    if kind not in BLOCKED:
                        frame = msg.get_msgbuf()
                        raw["to-simulator"].write(frame)
                        sim.sendall(frame)
                        continue
                    assert disarmed and (msg.get_srcSystem(), msg.get_srcComponent()) == (255, 190)
                    assert (msg.target_system, msg.target_component, msg.mission_type) == (1, 1, MISSION)
                    if kind == "MISSION_COUNT" and stage == 0:
                        assert msg.count > 0
                        note("withheld-count", count=msg.count)
                        responses.append(("requested-first", fixture.mission_request_encode(255, 190, 0, MISSION)))
                    elif kind in ("MISSION_ITEM", "MISSION_ITEM_INT") and stage == 1:
                        assert msg.seq == 0
                        note("withheld-first-item", message=kind, command=msg.command)
                        responses.append(("denied", fixture.mission_ack_encode(255, 190, mav.MAV_MISSION_DENIED, MISSION)))
                    else:
                        raise AssertionError(f"Unexpected control frame {kind} at stage {stage}")
                    stage += 1
            if responses and not vehicle.buf_len():
                for event, reply in responses:
                    frame = reply.pack(fixture)
                    fixture.seq = (fixture.seq + 1) % 256
                    stock.sendall(frame)
                    raw["to-stock"].write(frame)
                    raw["replies"].write(frame)
                    note(event)
                responses.clear()
        note("disconnected", stage=stage)


if __name__ == "__main__":
    run()
