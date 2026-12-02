"""Reset one stock loopback TCP connection while the simulator stays running."""
from contextlib import ExitStack
import json
from pathlib import Path
import select
import socket
import struct
import time

OUT = Path("/evidence")


def run():
    assert socket.if_nameindex() == [(1, "lo")]
    with ExitStack() as stack:
        events = stack.enter_context((OUT / "relay-events.jsonl").open("x", buffering=1))

        def note(event, **fields):
            print(json.dumps({"event": event, "us": time.time_ns() // 1000, **fields}), file=events)

        listener = stack.enter_context(socket.socket())
        listener.bind(("127.0.0.1", 5770))
        listener.listen(4)
        note("listening", interfaces=["lo"])
        sim = None
        client = None
        attempt = 0
        injected = False
        while True:
            channels = [listener]
            if sim is not None:
                channels.append(sim)
            if client is not None:
                channels.append(client)
            ready, _, _ = select.select(channels, [], [], 0.2)
            if listener in ready:
                incoming, address = listener.accept()
                if sim is None:
                    sim = stack.enter_context(socket.create_connection(("127.0.0.1", 5760), timeout=10))
                    sim.settimeout(None)
                stack.enter_context(incoming)
                attempt += 1
                note("accepted", attempt=attempt, peer=address[0])
                if client is not None:
                    client.close()
                client = incoming
                stock_up = stack.enter_context((OUT / f"from-stock-{attempt}.bin").open("xb", buffering=0))
                stock_down = stack.enter_context((OUT / f"to-stock-{attempt}.bin").open("xb", buffering=0))
            elif client in ready:
                data = client.recv(65536)
                if data:
                    sim.sendall(data)
                    stock_up.write(data)
                else:
                    client.close()
                    client = None
                    note("stock-eof", attempt=attempt)
            if sim in ready:
                data = sim.recv(65536)
                if not data:
                    note("simulator-eof")
                    return
                if client is not None:
                    client.sendall(data)
                    stock_down.write(data)
            if not injected and client is not None and (OUT / "reset-now").is_file():
                note("reset", attempt=attempt)
                client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                client.close()
                client = None
                injected = True
            if (OUT / "stop-relay").is_file():
                note("finished", attempts=attempt)
                return


if __name__ == "__main__":
    run()
