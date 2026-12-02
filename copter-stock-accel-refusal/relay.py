"""Return a refusal for one calibration request from the isolated stock client."""
from contextlib import ExitStack
import json
from pathlib import Path
import select
import socket
import time

from pymavlink.dialects.v20 import ardupilotmega as mav

OUT = Path("/evidence")


def run():
    assert socket.if_nameindex() == [(1, "lo")]
    decoder = mav.MAVLink(None)
    peer = mav.MAVLink(None, srcSystem=1, srcComponent=1)
    with ExitStack() as stack:
        raw_up = stack.enter_context((OUT / "from-stock.bin").open("xb", buffering=0))
        sim_up = stack.enter_context((OUT / "to-simulator.bin").open("xb", buffering=0))
        raw_down = stack.enter_context((OUT / "from-simulator.bin").open("xb", buffering=0))
        stock_down = stack.enter_context((OUT / "to-stock.bin").open("xb", buffering=0))
        events = stack.enter_context((OUT / "relay-events.jsonl").open("x", buffering=1))

        def note(event, **fields):
            print(json.dumps({"event": event, "us": time.time_ns() // 1000, **fields}), file=events)

        listener = stack.enter_context(socket.socket())
        listener.bind(("127.0.0.1", 5770))
        listener.listen(1)
        note("listening", interfaces=["lo"])
        client, address = listener.accept()
        stack.enter_context(client)
        sim = stack.enter_context(socket.create_connection(("127.0.0.1", 5760), timeout=10))
        sim.settimeout(None)
        note("accepted", peer=address[0])
        while True:
            ready, _, _ = select.select([sim, client], [], [], 10)
            if sim in ready:
                data = sim.recv(65536)
                if not data:
                    break
                raw_down.write(data)
                client.sendall(data)
                stock_down.write(data)
            if client in ready:
                data = client.recv(65536)
                if not data:
                    break
                raw_up.write(data)
                for message in decoder.parse_buffer(data) or ():
                    frame = message.get_msgbuf()
                    if message.get_type() == "COMMAND_LONG" and message.command == mav.MAV_CMD_PREFLIGHT_CALIBRATION:
                        params = [getattr(message, f"param{i}") for i in range(1, 8)]
                        assert params == [0, 0, 0, 0, 1, 0, 0]
                        assert (message.target_system, message.target_component) == (1, 1)
                        reply = peer.command_ack_encode(message.command, mav.MAV_RESULT_DENIED, 0, 0,
                                                        message.get_srcSystem(), message.get_srcComponent())
                        packet = reply.pack(peer)
                        client.sendall(packet)
                        stock_down.write(packet)
                        note("refused-calibration", params=params, source=[message.get_srcSystem(), message.get_srcComponent()],
                             command=message.command, result=mav.MAV_RESULT_DENIED)
                    else:
                        sim.sendall(frame)
                        sim_up.write(frame)
        note("disconnected")


if __name__ == "__main__":
    run()
