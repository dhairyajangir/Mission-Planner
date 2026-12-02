"""Private loopback relay that withholds one valid parameter-file burst reply."""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import select
import socket
import struct
import time

from pymavlink.dialects.v20 import ardupilotmega

OUT = Path("/evidence")
FTP = struct.Struct("<HBBBBBBI")
MISSING_OFFSET = 2200


def relay():
    interfaces = [name for _, name in socket.if_nameindex()]
    assert interfaces == ["lo"]
    decoder = ardupilotmega.MAVLink(None)
    with ExitStack() as stack:
        events = stack.enter_context((OUT / "relay-events.jsonl").open("x", buffering=1))
        incoming = stack.enter_context((OUT / "from-simulator.bin").open("xb", buffering=0))
        forwarded = stack.enter_context((OUT / "to-stock.bin").open("xb", buffering=0))
        uplink = stack.enter_context((OUT / "from-stock.bin").open("xb", buffering=0))

        def note(event, **fields):
            print(json.dumps({"us": time.time_ns() // 1000, "event": event, **fields}), file=events)

        listener = stack.enter_context(socket.socket())
        listener.bind(("127.0.0.1", 5770))
        listener.listen(1)
        note("listening", interfaces=interfaces, client_port=5770, simulator_port=5760)
        stock, endpoint = listener.accept()
        stack.enter_context(stock)
        sim = stack.enter_context(socket.create_connection(("127.0.0.1", 5760), timeout=10))
        sim.settimeout(None)
        note("accepted", peer=endpoint[0])
        buffer = bytearray()
        dropped = False
        while True:
            readable, _, _ = select.select([stock, sim], [], [], 10)
            if stock in readable:
                data = stock.recv(65536)
                if not data:
                    break
                sim.sendall(data)
                uplink.write(data)
            if sim in readable:
                data = sim.recv(65536)
                if not data:
                    break
                incoming.write(data)
                buffer.extend(data)
                send = bytearray()
                while buffer:
                    version = buffer[0]
                    if version not in (253, 254):
                        send.append(buffer[0])
                        del buffer[0]
                        continue
                    header = 10 if version == 253 else 6
                    if len(buffer) < header:
                        break
                    signature = 13 if version == 253 and buffer[2] & 1 else 0
                    length = header + buffer[1] + 2 + signature
                    if len(buffer) < length:
                        break
                    packet = bytes(buffer[:length])
                    del buffer[:length]
                    msgid = int.from_bytes(packet[7:10], "little") if version == 253 else packet[5]
                    if not dropped and msgid == 110:
                        message = decoder.decode(bytearray(packet))
                        sequence, session, op, size, req, complete, _, offset = FTP.unpack_from(bytes(message.payload))
                        if message.get_srcSystem() == 1 and message.target_system == 255 and (op, req, offset) == (128, 15, MISSING_OFFSET):
                            assert size > 0 and complete == 0
                            (OUT / "dropped.bin").write_bytes(packet)
                            note("withheld-one-burst-reply", sequence=sequence, session=session, offset=offset,
                                 length=size, sha256=hashlib.sha256(packet).hexdigest())
                            dropped = True
                            continue
                    send.extend(packet)
                if send:
                    stock.sendall(send)
                    forwarded.write(send)
        assert dropped and not buffer
        note("disconnected", altered_replies=1)


if __name__ == "__main__":
    relay()
