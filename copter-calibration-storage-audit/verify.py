"""Read calibration records from archived Copter storage images and telemetry."""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EVIDENCE = ROOT / "sitl-evidence"
FIRMWARE = ROOT / "ardupilot-source/ardupilot-master"
sys.path.insert(0, str(EVIDENCE / "python"))
from pymavlink.dialects.v20 import ardupilotmega as mavlink

CAL = EVIDENCE / "command-ack-calibration_full"
RESTART = EVIDENCE / "accel-calibration-reboot"
SIZES = {1: 1, 2: 2, 3: 4, 4: 4, 5: 12}
CALIBRATION = re.compile(r"_(?:ACC[23]?(?:SCAL|OFFS|_ID)|ACC[12]_CALTEMP)$")


def image(path, expected_hash):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected_hash
    assert len(data) == 16384 and data[:4] == b"PA\x06\x00"
    records = {}
    pos = 4
    while pos + 4 <= len(data):
        header, = struct.unpack_from("<I", data, pos)
        key = (header & 255) | ((header >> 5) & 256)
        kind = (header >> 8) & 31
        group = header >> 14
        if kind == 31 or key == 511 or header in (0, 0xffffffff):
            assert (kind, key, group) == (31, 511, 255)
            return records, pos
        assert (key, group) not in records and kind in SIZES
        end = pos + 4 + SIZES[kind]
        assert end <= len(data)
        records[key, group] = (pos, kind, data[pos + 4:end])
        pos = end
    raise ValueError(f"No parameter sentinel in {path.name}")


def named_fields():
    params = (FIRMWARE / "ArduCopter/Parameters.h").read_text()
    prefix = re.search(r"k_param_format_version\s*=\s*0,[^}]*?k_param_ins,", params).group()
    assert re.findall(r"\bk_param_\w+", prefix) == [
        "k_param_format_version", "k_param_software_type", "k_param_ins_old", "k_param_ins",
    ]
    sensor = (FIRMWARE / "libraries/AP_InertialSensor/AP_InertialSensor.cpp").read_text()
    groups = {}
    for suffix, group in re.findall(r'AP_GROUPINFO\("([^"]+)",\s*(\d+),\s*AP_InertialSensor,', sensor):
        if CALIBRATION.fullmatch(suffix):
            groups[int(group)] = "INS" + suffix
    assert len(groups) == 11
    return groups


def wire(path, expected_digest):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected_digest
    parser = mavlink.MAVLink(None)
    parser.robust_parsing = True
    values = {}
    messages = parser.parse_buffer(raw)
    for msg in messages:
        if msg.get_type() == "PARAM_VALUE" and msg.param_id.startswith("INS_ACC"):
            assert (msg.get_srcSystem(), msg.get_srcComponent()) == (1, 1)
            if msg.param_id in values:
                assert values[msg.param_id] == msg.param_value
            values[msg.param_id] = msg.param_value
    return values, messages


def check_restart_messages(messages, values, summary):
    result = json.loads((RESTART / "result.json").read_bytes())
    assert not result["errors"]
    assert result["observed_after_reboot"] == result["expected_from_prior_capture"] == values
    assert hashlib.sha256((RESTART / "readback-source.py").read_bytes()).hexdigest() == summary["readback_source_sha256"]
    ids = ["INS_ACC_ID", "INS_ACC2_ID"]
    first_sensor = [f"INS_ACC{field}_{axis}" for field in ("OFFS", "SCAL") for axis in "XYZ"]
    second_sensor = [f"INS_ACC2{field}_{axis}" for field in ("OFFS", "SCAL") for axis in "XYZ"]
    assert list(result["observed_after_reboot"]) == ids + first_sensor + second_sensor
    reports = [m for m in messages if m.get_type() in ("PARAM_VALUE", "STATUSTEXT")]
    assert all((m.get_srcSystem(), m.get_srcComponent()) == (1, 1) for m in reports)
    presses = {"BARO1_GND_PRESS": 94504.2578125, "BARO2_GND_PRESS": 94503.390625}
    expected_order = (ids + first_sensor + ["Barometer 1 calibration complete", "Barometer 2 calibration complete"]
                      + list(presses) + ids + second_sensor)
    assert [m.param_id if m.get_type() == "PARAM_VALUE" else m.text for m in reports] == expected_order
    for m in reports:
        if m.get_type() == "PARAM_VALUE":
            assert m.param_count == 1391
            assert m.param_type == (mavlink.MAV_PARAM_TYPE_INT32 if m.param_id in ids else mavlink.MAV_PARAM_TYPE_REAL32)
            if m.param_id in presses:
                assert m.param_value == presses[m.param_id]


def comparison():
    summary = json.loads((RESTART / "summary.json").read_bytes())
    original, stop = image(CAL / "eeprom.bin", summary["original_storage_sha256"])
    before, copy_stop = image(RESTART / "eeprom-before.bin", summary["original_storage_sha256"])
    after, new_stop = image(RESTART / "eeprom.bin", summary["reboot_storage_after_shutdown_sha256"])
    assert (original, stop) == (before, copy_stop)
    assert (len(original), stop, len(after), new_stop) == (41, 381, 44, 405)
    assert before.keys() <= after.keys()
    assert sum(before[k] != after[k] for k in before) == 7
    groups = named_fields()
    completed, calibration_messages = wire(CAL / "to_client_output.bin", summary["source_capture_sha256"])
    restarted, restart_messages = wire(RESTART / "downlink.bin", summary["readback_capture_sha256"])
    check_restart_messages(restart_messages, restarted, summary)
    success, = [i for i, m in enumerate(calibration_messages)
                if m.get_type() == "STATUSTEXT" and m.text == "Calibration successful"]
    assert set(completed) == {m.param_id for m in calibration_messages[:success]
                              if m.get_type() == "PARAM_VALUE" and m.param_id.startswith("INS_ACC")}
    assert (3, 50) not in before and (3, 50) not in after
    assert len(completed) == 23 and len(restarted) == 14
    assert summary["parameter_values"] == restarted
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(["parameter", "storage_group", "value_byte_offset", "stored_value", "post_restart_wire_value"])
    fields = {}
    for group, name in sorted(groups.items()):
        record = before[3, group]
        assert after[3, group] == record
        pos, kind, payload = record
        expected_kind = 3 if name.endswith("_ID") else 4 if name.endswith("_CALTEMP") else 5
        assert kind == expected_kind
        values = struct.unpack({3: "<i", 4: "<f", 5: "<fff"}[kind], payload)
        for i, value in enumerate(values):
            field = name + "_" + "XYZ"[i] if kind == 5 else name
            fields[field] = value
            writer.writerow([field, group, pos + 4 + i * 4, value, restarted.get(field, "")])
    assert fields == completed and restarted.items() <= fields.items()
    assert fields["INS_ACC3_ID"] == 0 and fields["INS_ACC1_CALTEMP"] == fields["INS_ACC2_CALTEMP"]
    incomplete = [
        ("start", "ebed787a3b77ebae571069c3dc6de195917b03c1a823883845ee955ccfc179f8"),
        ("step", "3f000c6f55151aa693ff0959bf16b87be325988ed6c7dde88ea9c8eb3702c909"),
    ]
    for case, digest in incomplete:
        initial, boundary = image(EVIDENCE / f"command-ack-calibration_{case}/eeprom.bin", digest)
        assert (len(initial), boundary) == (29, 231)
        assert {g for g in groups if (3, g) in initial} == {33, 34}
    return text.getvalue()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    assert comparison() == (HERE / "storage-values.csv").read_text(encoding="utf8")
    print("23 calibration fields persisted in 11 stored records; 14 independently read after restart")
