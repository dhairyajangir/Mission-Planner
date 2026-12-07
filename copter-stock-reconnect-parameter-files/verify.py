"""Reassemble and compare the two archived stock parameter reads without a link."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "gui-original-copter-link-recovery" / "visible-hud"
HASHES = ("e28c7d36044317a030497ba72edb94e2d8364ff10af6b584817e4b095ae81dfa",
          "294cb1ceb6dac4fa0bf8f66f30c7cf4e92444ac4747cc2383f1342056d91ed78")
FTP_HEADER = struct.Struct("<HBBBBBBI")


def messages(stream):
    from pymavlink.dialects.v20 import ardupilotmega
    parser = ardupilotmega.MAVLink(None)
    parser.robust_parsing = True
    return parser.parse_buffer(gzip.decompress((RUN / (stream + ".bin.gz")).read_bytes()))


def ftp(frame):
    assert frame.get_msgId() == 110 and frame.target_network == 0
    raw = bytes(frame.payload)
    sequence, session, op, size, request, complete, padding, offset = FTP_HEADER.unpack_from(raw)
    assert session == padding == 0
    return sequence, op, size, request, complete, offset, raw[12:12 + size]


def read_session(number):
    uplink = messages(f"up-{number}")
    assert all(m.get_type() not in ("PARAM_REQUEST_LIST", "PARAM_REQUEST_READ", "PARAM_SET") for m in uplink)
    uploads = [m for m in uplink if m.get_type() == "FILE_TRANSFER_PROTOCOL"]
    assert len(uploads) == 3
    assert all((m.get_srcSystem(), m.get_srcComponent()) == (255, 190) for m in uploads)
    assert Counter((m.target_system, m.target_component) for m in uploads) == {(0, 0): 1, (1, 1): 2}
    requests = [ftp(m) for m in uploads]
    assert [(seq, op, size, req, end, off) for seq, op, size, req, end, off, _ in requests] == [
        (0, 2, 0, 0, 0, 0), (1, 4, 31, 0, 0, 0), (2, 15, 110, 0, 0, 0)]
    assert requests[1][-1] == b"@PARAM/param.pck?withdefaults=1"
    downlink = messages(f"down-{number}")
    incidental = [m for m in downlink if m.get_type() == "PARAM_VALUE"]
    assert len(incidental) == (21 if number == 1 else 1)
    assert all(m.param_index == 65535 and m.param_count == 1431 for m in incidental)
    replies = [m for m in downlink if m.get_type() == "FILE_TRANSFER_PROTOCOL"]
    assert len(replies) == 149
    assert all((m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component)
               == (1, 1, 255, 190) for m in replies)
    parts = [ftp(m) for m in replies]
    assert [part[0] for part in parts] == list(range(1, 150))
    assert parts[0][1:] == (128, 0, 2, 0, 0, b"")
    assert parts[1][1:] == (128, 4, 4, 0, 0, struct.pack("<I", 17172))
    content = bytearray()
    for _, op, size, req, finished, offset, data in parts[2:-1]:
        assert op == 128 and req == 15 and not finished and offset == len(content)
        assert 0 < size == len(data) <= 110
        content.extend(data)
    assert parts[-1][1:] == (129, 1, 15, 1, len(content), b"\x06")
    assert sha256(content).hexdigest() == HASHES[number - 1]
    return bytes(content)


def record_sizes(data, names):
    """Count actual encoded lengths and block padding separately."""
    pos = 6
    padding = 0
    sizes = {}
    for name in names:
        while data[pos] == 0:
            padding += 1
            pos += 1
        tag, lengths = data[pos:pos + 2]
        width = (1, 2, 4, 4)[(tag & 15) - 1]
        explicit_default = tag >> 4
        record_len = 2 + (lengths >> 4) + 1 + width * (1 + explicit_default)
        sizes[name] = (record_len, explicit_default)
        pos += record_len
    assert pos == len(data)
    return sizes, padding


def verify():
    vendor = str(ROOT / "sitl-evidence/python")
    if vendor not in sys.path:
        sys.path.insert(0, vendor)
    from pymavlink.mavftp import MAVFTP
    unpack = runpy.run_path(str(ROOT / "research-tools/verify-copter-parameter-views.py"))["unpack_parameters"]
    files = [read_session(i) for i in (1, 2)]
    records = [unpack(f) for f in files]
    for f, entries in zip(files, records):
        assert struct.unpack_from("<HHH", f) == (0x671C, 1431, 1431)
        parsed = MAVFTP.ftp_param_decode(f)
        assert len(parsed.params) == len(parsed.defaults) == len(entries) == 1431
        assert {n.decode(): v for n, v, _ in parsed.params} == {k: t[0] for k, t in entries.items()}
        assert {n.decode(): v for n, v, _ in parsed.defaults} == {k: t[1] for k, t in entries.items()}
    before, after = records
    assert list(before) == list(after)
    assert all(before[n][1] == after[n][1] for n in before)
    # These names were edited in two separate stock GUI captures. In this
    # reconnect capture each read returns the default as the current value.
    for name, default in (("NTF_LED_BRIGHT", 3), ("FLTMODE1", 7)):
        assert before[name] == after[name] == (default, default), name
    changes = {n: (before[n][0], after[n][0]) for n in before if before[n][0] != after[n][0]}
    assert changes == {"BARO1_GND_PRESS": (94502.828125, 101325.0625),
                       "BARO2_GND_PRESS": (94502.4765625, 101324.9453125),
                       "MIS_TOTAL": (0, 1), "STAT_RUNTIME": (0, 30)}
    (sizes1, pad1), (sizes2, pad2) = [record_sizes(f, r) for f, r in zip(files, records)]
    assert {n: (sizes1[n], sizes2[n]) for n in before if sizes1[n] != sizes2[n]} == {
        "MIS_TOTAL": ((13, 0), (15, 1)), "STAT_RUNTIME": ((13, 0), (17, 1))}
    assert (pad1, pad2) == (32, 30)
    assert [len(f) for f in files] == [15968, 15972]
    gap = messages("during-1")
    assert all(m.get_type() != "FILE_TRANSFER_PROTOCOL" for m in gap)
    assert sum(m.get_type() == "PARAM_VALUE" for m in gap) == 4
    original = gzip.decompress((RUN / "full-release.log.gz").read_bytes())
    assert sha256(original).hexdigest() == "60151ec15520716b7bc800307260438b169865f88cce6f4b828cd278fb406021"
    log = original.decode("utf-8", "replace").splitlines()
    ends = [line.strip().split(" - ")[-1] for line in log if "MAVFtp - Done " in line]
    assert ends == ["Done 0 15968", "Done 0 15972"]
    retain = runpy.run_path(str(RUN.parent / "run.py"))["retain_release_log"]
    with TemporaryDirectory() as temp:
        scratch = Path(temp)
        (scratch / "release.log").write_bytes(original)
        retain(scratch, scratch)
        assert gzip.decompress((scratch / "full-release.log.gz").read_bytes()) == original
        excerpt = (scratch / "release-excerpt.log").read_text(encoding="utf-8").splitlines()
        assert [line for line in excerpt if "MAVFtp - Done " in line] == [
            line for line in log if "MAVFtp - Done " in line]
        assert not any("HUD 1 hz drawtime" in line for line in excerpt)
    for i in (1790, 2596):
        assert "MAVFtp - Done " in log[i - 1] and "kCmdBurstReadFile kErrEOF" in log[i]
    return {"completed_packed_reads": len(files), "parameter_names_each": len(before),
            "matching_defaults": len(before), "changed_values": len(changes),
            "estimated_bytes_each": 17172, "first_bytes": len(files[0]), "second_bytes": len(files[1]),
            "data_replies_each": 146, "client_byte_completions": len(ends)}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
