"""Verify the retained modified-app LOG_DISARMED edit, DataFlash entry and readbacks."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "python"))
from pymavlink import DFReader


def verify():
    log = HERE / "logs/00000001.BIN"
    assert sha256(log.read_bytes()).hexdigest() == "0a576b52cf648fc4805e4aab74bbab3b1949b0b39ecac7c1adc2fc727f4cebeb"
    reader = DFReader.DFReader_binary(str(log), zero_time_base=True)
    names = []
    firmware = []
    observed = []
    while (message := reader.recv_match(type=["PARM", "MSG"])) is not None:
        if message.get_type() == "MSG":
            if message.Message.startswith("ArduCopter "):
                firmware.append(message.Message)
        else:
            names.append(message.Name)
            if message.Name == "LOG_DISARMED":
                observed.append((message.TimeUS, message.Value, message.Default))
    assert firmware == ["ArduCopter V4.8.0-dev (72b23820)"]
    assert len(names) == 1433 and observed == [(235021787, 1.0, 0.0)]

    application = dict(line.split("=", 1) for line in (HERE / "application-result.txt").read_text().splitlines())
    assert application["scope"] == "modified app, plugin-disabled, file-spool transport, disposable local SITL"
    assert (application["initial_value"], application["readback"], application["restore_ok"],
            application["restored_value"]) == ("0.0", "1.0", "True", "0.0")
    for filename, expected in [("independent-readback.json", 1), ("independent-restored.json", 0)]:
        reading = json.loads((HERE / filename).read_text())
        assert reading["scope"] == "read-only standalone MAVLink client via SITL secondary TCP serial endpoint"
        assert reading["parameter"] == "LOG_DISARMED" and reading["target"] == "127.0.0.1:6582"
        assert (reading["system"], reading["component"], reading["value"]) == (1, 1, expected)
        assert reading["passed"] is True and reading["errors"] == []
    print("Modified app: 0 -> 1 -> 0. DataFlash: one LOG_DISARMED entry, value 1, default 0.")
    print("Independent same-session readbacks: 1 after the edit, 0 after restoration.")


if __name__ == "__main__":
    verify()
