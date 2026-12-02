"""Verify the archived seed, independent boots and both stock parameter downloads."""
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STOCK = HERE / "stock"
FTP_HEADER = struct.Struct("<HBBBBBBI")
NAMES = ("BATT_LOW_VOLT", "BATT_LOW_TIMER", "BATT_FS_LOW_ACT")
CAPTURES = {
    "battery-before.png": "85b2530aa826463206b9191f6dd0815654c7b95320bd57836b23a87442647415",
    "battery-after.png": "7f8d50b5923254bb6f884f7629e8e0219fce20a8facabf2a0d5ac0a17fa771af",
    "action-before.png": "539051eda07c63a085620c63e56a36e31f0f8276d8ad3f8db1b992aa6766d494",
    "action-after.png": "405de41a4bcb57685a05c09a1a0e83e1d99e28fb8c2ed78d510bd5a938932552",
    "reconnect-port.png": "2422820f69ab0b43effbdb75db0e3a23fc3f0e3f15b5c9e92fa9f9b50602ebd3",
    "vehicle-1.tlog.gz": "4f11d6d931d2ea847ad63e28708f784c510064c5544eaf31e363d48b789dd918",
    "vehicle-2.tlog.gz": "a5feb1ef55370b513d0b0d4589740c0ec25db19c8d70df3094ddb2ad7a901f6b",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_serial(path, mavlink, console=()):
    parser = mavlink.MAVLink(None)
    parser.robust_parsing = bool(console)
    frames = parser.parse_buffer(path.read_bytes())
    assert parser.buf_len() == 0 and frames
    extras = [m for m in frames if m.get_type() == "BAD_DATA"]
    assert all(msg.reason == "Bad prefix" for msg in extras)
    assert tuple(bytes(msg.data) for msg in extras) == console
    return [m for m in frames if m.get_type() != "BAD_DATA"]


def standalone(label, summary, mavlink):
    case = HERE / "run1" / label
    result = json.loads((case / "result.json").read_text())
    assert "error" not in result
    seed = summary["archive_seed_sha256"] if label == "seeded" else None
    assert result["input_eeprom_sha256"] == seed
    assert result["post_eeprom_sha256"] == digest(case / "eeprom.bin")
    for direction in ("uplink", "downlink"):
        assert result[direction + "_sha256"] == digest(case / (direction + ".bin"))
    up = parse_serial(case / "uplink.bin", mavlink)
    assert [m.get_type() for m in up] == ["HEARTBEAT"] + ["PARAM_REQUEST_READ"] * len(NAMES)
    assert all((m.get_srcSystem(), m.get_srcComponent()) == (253, 190) for m in up)
    for msg, name in zip(up[1:], NAMES):
        assert (msg.target_system, msg.target_component, msg.param_id, msg.param_index) == (1, 1, name, -1)
    prefix = b"\n\nInit ArduCopter V4.8.0-dev (72b23820)\n\nFree RAM: 524288\nBooting 0/0\n"
    if label == "fresh":
        prefix += b"Firmware change: erasing EEPROM...\ndone.\n"
    prefix += b"0 0 0 AP_Logger_File: buffer size=204800\n"
    down = parse_serial(case / "downlink.bin", mavlink, (prefix, b"Init Gyro", b"*"))
    hb = [m for m in down if m.get_type() == "HEARTBEAT"]
    assert len(hb) >= 2 and all(m.type == 2 and m.autopilot == 3 and not m.base_mode & 128 for m in hb)
    params = [m for m in down if m.get_type() == "PARAM_VALUE" and m.param_id in NAMES]
    assert all((m.get_srcSystem(), m.get_srcComponent(), m.param_index) == (1, 1, 65535) for m in params)
    assert [m.param_id for m in params] == list(NAMES)
    assert {m.param_id: m.to_dict() for m in params} == result["params"]
    return {m.param_id: m.param_value for m in params}


def ftp_payload(message):
    payload = bytes(message.payload)
    seq, session, op, size, req, complete, pad, offset = FTP_HEADER.unpack_from(payload)
    assert message.target_network == session == pad == 0
    return seq, op, size, req, complete, offset, payload[12:12 + size]


def stock_file(index, mavlink, tlog_records, ftp_decoder, hb_count):
    data = gzip.decompress((STOCK / f"vehicle-{index}.tlog.gz").read_bytes())
    records = [msg for _, msg in tlog_records(data, mavlink)]
    outgoing = [m for m in records if m.get_srcSystem() == 255]
    assert not any(m.get_type() in {"PARAM_SET", "PARAM_EXT_SET", "SET_MODE"} for m in outgoing)
    commands = {m.command for m in outgoing if m.get_type() in {"COMMAND_INT", "COMMAND_LONG"}}
    assert commands <= {511, 512, 520, 42428}
    heartbeats = [m for m in records if m.get_type() == "HEARTBEAT" and m.get_srcSystem() == 1]
    assert len(heartbeats) == hb_count and all(not m.base_mode & 128 for m in heartbeats)
    boot_times = [m.time_boot_ms for m in records if m.get_type() == "GLOBAL_POSITION_INT" and m.get_srcSystem() == 1]
    assert boot_times
    up = [ftp_payload(m) for m in outgoing if m.get_type() == "FILE_TRANSFER_PROTOCOL"]
    assert [[seq, op, off] for seq, op, _, _, _, off, _ in up] == [[0, 2, 0], [1, 4, 0], [2, 15, 0]]
    assert up[1][-1] == b"@PARAM/param.pck?withdefaults=1"
    replies = [m for m in records if m.get_srcSystem() == 1 and m.get_type() == "FILE_TRANSFER_PROTOCOL"]
    assert all((m.get_srcComponent(), m.target_system, m.target_component) == (1, 255, 190) for m in replies)
    responses = [ftp_payload(m) for m in replies]
    assert [response[0] for response in responses] == list(range(1, 150))
    assert responses[0][1:6] == (128, 0, 2, 0, 0)
    assert responses[1][1:6] == (128, 4, 4, 0, 0)
    packed = bytearray()
    for _, op, size, req, complete, offset, body in responses[2:-1]:
        assert (op, req, complete, offset) == (128, 15, 0, len(packed))
        assert 0 < size == len(body) <= 110
        packed.extend(body)
    assert len(packed) == 16010
    assert responses[-1][1:] == (129, 1, 15, 1, len(packed), b"\x06")
    assert struct.unpack_from("<HHH", packed) == (0x671C, 1431, 1431)
    decoded = ftp_decoder(bytes(packed))
    values = {k.decode(): v for k, v, _ in decoded.params}
    defaults = {k.decode(): v for k, v, _ in decoded.defaults}
    assert len(values) == len(defaults) == 1431
    return {k: values[k] for k in NAMES}, {k: defaults[k] for k in NAMES}, min(boot_times), max(boot_times)


def verify():
    evidence = ROOT / "sitl-evidence"
    source = evidence / "archive-copter-battery-failsafe"
    sys.path.insert(0, str(evidence / "python"))
    from pymavlink.dialects.v20 import ardupilotmega
    from pymavlink.mavftp import MAVFTP

    decoder_dir = ROOT / "copter-rally-restart-readback"
    sys.path.insert(0, str(decoder_dir))
    try:
        read_tlog = runpy.run_path(str(decoder_dir / "verify_plan.py"))["tlog_records"]
    finally:
        sys.path.pop(0)

    report = json.loads((HERE / "run1/results.json").read_text())
    archived = json.loads((source / "results.json").read_text())
    assert report["interfaces"] == ["lo"]
    assert report["binary_sha256"] == archived["binary_sha256"] == digest(evidence / "archive-built/arducopter")
    assert report["archive_report_sha256"] == digest(source / "results.json")
    assert report["archive_seed_sha256"] == report["archive_seed_sha256_after"] == digest(source / "eeprom.bin")
    fresh = standalone("fresh", report, ardupilotmega)
    seeded = standalone("seeded", report, ardupilotmega)
    assert fresh == report["fresh"] == dict(zip(NAMES, (10.5, 10.0, 0.0)))
    assert seeded == report["seeded"] == report["expected"]
    assert seeded == {NAMES[0]: archived["checks"]["raise_threshold"]["confirmed_v"],
                      **{name: archived["checks"]["configuration"]["values"][name] for name in NAMES[1:]}}
    assert all(fresh[name] != seeded[name] for name in NAMES)

    observation = (STOCK / "observation.log").read_text()
    assert report["archive_seed_sha256"] + "  /sim/eeprom.bin" in observation
    assert report["binary_sha256"] + "  /sim/arducopter" in observation
    assert (STOCK / "copter.log").read_text().count("Starting sketch 'ArduCopter'") == 1
    archive = json.loads((STOCK / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317 and not (archive["changed"] or archive["missing"])
    release = (STOCK / "release.log").read_text(encoding="utf-8", errors="replace")
    assert release.count("MAVFtp - Done 0 16010") == release.count("kCmdBurstReadFile kErrEOF") == 2
    before = stock_file(1, ardupilotmega, read_tlog, MAVFTP.ftp_param_decode, 221)
    after = stock_file(2, ardupilotmega, read_tlog, MAVFTP.ftp_param_decode, 124)
    assert before[:2] == after[:2] == (seeded, fresh)
    assert before[3] < after[2]
    for name, value in CAPTURES.items():
        assert digest(STOCK / name) == value


if __name__ == "__main__":
    verify()
    print("PASS Copter non-default parameter restart, reconnect and stock display captures")
