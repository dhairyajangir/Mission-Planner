"""Replay fixed historical reports to stock Mission Planner. No firmware or parameter writes."""
import json
import socket
import time
from pathlib import Path

import vehicle
from vehicle import m

HERE = Path(__file__).resolve().parent
EVIDENCE = Path("/evidence")


class CalibrationPeer(vehicle.Vehicle):
    def __init__(self, params, log):
        vehicle.PROFILES["display"] = dict(
            type=m.MAV_TYPE_QUADROTOR, autopilot=m.MAV_AUTOPILOT_ARDUPILOTMEGA,
            sw=0x04080000, text="ArduCopter V4.8.0-dev (display replay peer)",
        )
        super().__init__("display", params, log)
        self.fixtures = json.loads((HERE / "reports.json").read_text())
        self.attempt = 0
        self.pending = None
        self.failure_sent = False

    def send(self, msg):
        super().send(msg)
        self.mav.seq = (self.mav.seq + 1) % 256

    def handle(self, msg):
        if msg.get_type() in {"PARAM_SET", "PARAM_EXT_SET"}:
            self.note("ignored-state-change", msg=msg.get_type())
            return
        if msg.get_type() == "COMMAND_LONG" and msg.command == m.MAV_CMD_DO_START_MAG_CAL:
            self.attempt += 1
            self.pending = time.monotonic() + 2.0
        super().handle(msg)

    def emit(self, key):
        fields = self.fixtures[key].copy()
        kind = fields.pop("mavpackettype")
        message = getattr(m, f"MAVLink_{kind.lower()}_message")(**fields)
        self.send(message)
        self.note("tx-calibration", fixture=key, msg=kind, fields=fields)

    def scheduled(self):
        if self.pending is not None and time.monotonic() >= self.pending:
            self.pending = None
            self.emit("progress" if self.attempt == 1 else "successful")
        if self.attempt == 1 and self.pending is None and not self.failure_sent and (EVIDENCE / "report-failure").exists():
            self.failure_sent = True
            self.emit("failed")


def serve():
    assert [name for _, name in socket.if_nameindex()] == ["lo"]
    params = json.loads((HERE / "params.json").read_text())["params"]
    with socket.socket() as server, (EVIDENCE / "vehicle-events.jsonl").open("x") as log:
        server.bind(("127.0.0.1", 15960))
        server.listen(1)
        replay = CalibrationPeer(params, log)
        replay.note("listen", interfaces=["lo"], params=len(params))
        conn, endpoint = server.accept()
        with conn:
            replay.note("accept", peer=list(endpoint))
            conn.settimeout(0.05)
            last = 0
            while True:
                now = time.monotonic()
                if now - last >= 1.0:
                    replay.heartbeat()
                    last = now
                try:
                    data = conn.recv(8192)
                    if not data:
                        break
                    for msg in replay.mav.parse_buffer(data) or []:
                        replay.handle(msg)
                except TimeoutError:
                    pass
                replay.scheduled()
                for packet in replay.out:
                    conn.sendall(packet)
                replay.out.clear()


if __name__ == "__main__":
    serve()
