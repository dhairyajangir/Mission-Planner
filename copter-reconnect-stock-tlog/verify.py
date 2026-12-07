"""Compare one stock PLAN telemetry log's packed input with its generated parameter records."""
from collections import Counter
from hashlib import sha256
import gzip
import math
from pathlib import Path
import runpy
import struct
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink.mavftp import MAVFTP

PLAN = ROOT / "gui-original-copter-plan-download"
RECONNECT = ROOT / "gui-original-copter-link-recovery/visible-hud"
PACKED_TYPES = {1: 2, 2: 4, 3: 6, 4: 9}


def exported_value(value, packed_type):
    # MAVLinkParam.GetValue rounds REAL32 before the logger casts its result to float.
    if packed_type == 4 and value:
        scale = 10.0 ** (math.floor(math.log10(abs(value))) + 1)
        value = scale * round(value / scale, 7)
    return struct.unpack("<f", struct.pack("<f", value))[0]


def verify():
    file = (PLAN / "vehicle.tlog.gz").read_bytes()
    assert sha256(file).hexdigest() == "88e5942c7e7f534555f42c5c2258b9d025d3d450662017dc9cc504eaaa97faab"
    messages = list(runpy.run_path(str(PLAN / "verify.py"))["release_messages"](gzip.decompress(file)))
    ftp = runpy.run_path(str(ROOT / "copter-stock-reconnect-parameter-files/verify.py"))["ftp"]
    payload = bytearray()
    opened = False
    end_stamp = None
    blocks = 0
    generated = []
    other = []
    for stamp, msg in messages:
        source = (msg.get_srcSystem(), msg.get_srcComponent())
        if msg.get_type() == "PARAM_VALUE":
            assert source == (1, 1)
            if msg.param_index == 0:
                generated.append((stamp, msg))
            else:
                other.append(msg)
        if msg.get_type() != "FILE_TRANSFER_PROTOCOL":
            continue
        _, opcode, size, request, _, offset, piece = ftp(msg)
        if source == (255, 190) and opcode == 4:
            assert not opened and piece == b"@PARAM/param.pck?withdefaults=1"
            opened = True
        if source == (1, 1) and request == 15:
            assert opened and (msg.target_system, msg.target_component) == (255, 190)
            assert end_stamp is None and offset == len(payload)
            if opcode == 128:
                assert size == len(piece) and size > 0
                payload.extend(piece)
                blocks += 1
            else:
                assert opcode == 129 and piece == b"\x06"
                end_stamp = stamp
    assert (blocks, len(payload)) == (146, 15968)
    assert sha256(payload).hexdigest() == "deddbfc0b6d9793a55ce59c8df426ae95aa03f1d9af985ca605f1db0576dc695"
    assert end_stamp < generated[0][0] <= generated[-1][0]
    assert struct.unpack_from("<HHH", payload) == (0x671C, 1431, 1431)
    packed = MAVFTP.ftp_param_decode(bytes(payload)).params
    assert len(generated) == len(packed) == len({name for name, _, _ in packed}) == 1431
    assert len(other) == 26 and all(m.param_index == 65535 and m.param_count == 1431 for m in other)
    steps = Counter()
    for index, ((_, message), (name, value, kind)) in enumerate(zip(generated, packed)):
        assert message.param_id == name.decode() and message.param_type == PACKED_TYPES[kind]
        assert message.param_count == 1431 and message.get_msgbuf()[0] == 0xfe
        assert message.get_seq() == index % 256
        assert exported_value(value, kind) == message.param_value, name
        if value != message.param_value:
            assert kind == 4
            before, after = struct.unpack("<II", struct.pack("<ff", value, message.param_value))
            steps[abs(before - after)] += 1
    assert steps == {1: 9, 2: 2}
    log = gzip.decompress((RECONNECT / "full-release.log.gz").read_bytes())
    assert sha256(log).hexdigest() == "60151ec15520716b7bc800307260438b169865f88cce6f4b828cd278fb406021"
    for time in ("18-57-01", "18-57-48"):
        assert f"creating logfile 2026-11-22 {time}.tlog".encode() in log
    print("PLAN run: 1,431 generated records match the packed names, order, types and exported values.")
    print("Eleven REAL32 values differ from their packed values: nine by one float step, two by two.")


if __name__ == "__main__":
    verify()
