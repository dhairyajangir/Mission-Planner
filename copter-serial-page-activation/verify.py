"""Check the archived component exception and reconstruct the successful GUI's UART file."""
import csv
import gzip
import re
import runpy
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PROBE = BASE / "sitl-evidence/page-state-exceptions"
GUI = BASE / "gui-original-copter-peripheral-views"


def verify():
    with (PROBE / "page-state.csv").open(encoding="utf-8-sig", newline="") as stream:
        record = next(row for row in csv.DictReader(stream) if row["page"] == "ConfigSerial")
    assert record["status"] == "exception"
    assert record["detail"] == (
        "NullReferenceException: Object reference not set to an instance of an object. "
        "AT at MissionPlanner.GCSViews.ConfigurationView.ConfigSerial.Activate()"
    )
    assert "connected; parameters: 1431" in (PROBE / "console.txt").read_text(encoding="utf-8-sig")

    existing = runpy.run_path(str(GUI / "verify.py"))
    result = existing["inspect"](GUI)
    assert (result["matching_release_files"], result["heartbeats"], result["armed_heartbeats"]) == (1317, 339, 0)
    capture = result["pages"]["serial"]
    assert capture["selected_gcs_messages_first_6s"] == {"FILE_TRANSFER_PROTOCOL": 12, "HEARTBEAT": 6}
    assert capture["ftp_first_6s"][1]["open_read_only_path"] == "@SYS/uarts.txt"

    log = (GUI / "observation.log").read_text()
    stamp = re.search(r"(?m)^(\S+Z): click [^\n]+ label serial$", log).group(1)
    start = datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    data = gzip.decompress((GUI / "vehicle.tlog.gz").read_bytes())
    content = bytearray()
    read_offsets = []
    ended = False
    for us, system, component, kind, payload in existing["TOOLS"]["packets"](data):
        if kind != 110 or (system, component) != (1, 1) or not start <= us / 1_000_000 < start + 6:
            continue
        # MAVLink 2 can omit trailing zero bytes. Restore the fixed-length FTP payload.
        header = payload[3:].ljust(251, b"\0")
        opcode, size, request = header[3:6]
        if request != 5:  # ReadFile
            continue
        offset = int.from_bytes(header[8:12], "little")
        if opcode == 128:  # ACK
            assert not ended and offset == len(content)
            read_offsets.append(offset)
            content.extend(header[12:12 + size])
        else:
            assert not ended and opcode == 129 and size == 1 and header[12] == 6  # EOF
            ended = True
    assert ended and len(content) == 712 and read_offsets == list(range(0, 641, 80))
    assert content.startswith(b"UARTV1\n")
    assert re.findall(rb"(?m)^SERIAL(\d+) ", content) == [str(i).encode() for i in range(9)]
    tree = (GUI / "windows-serial.txt").read_text()
    assert re.findall(r'"SERIAL PORT (\d+)', tree) == [str(i) for i in range(1, 8)]
    assert tree.count('"Set Bitmask"') == 7
    return {"uart_bytes": len(content), "read_replies": len(read_offsets),
            "visible_rows": len(re.findall(r'"SERIAL PORT (\d+)', tree)),
            "bitmask_controls": tree.count('"Set Bitmask"')}


if __name__ == "__main__":
    print(verify())
