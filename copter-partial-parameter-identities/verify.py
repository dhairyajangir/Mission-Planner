"""Compare archived stock Copter partial parameter lists with numbered vehicle records."""
import gzip
from collections import Counter
from pathlib import Path
import re
import runpy
import struct

ROOT = Path(__file__).resolve().parents[1]
LOADING = ROOT / "gui-original-copter-param-loading"
RETRY = ROOT / "gui-original-copter-param-retry/connected"
packets = runpy.run_path(str(LOADING / "verify.py"))["packets"]
records = runpy.run_path(str(ROOT / "gui-original-copter-adsb-display/verify.py"))["records"]
VALUE = struct.Struct("<fHH16sB")
UNNUMBERED = 65535
SHARED = {
    "ESC_CALIBRATION": 24, "CAM1_TYPE": 46, "CAM2_TYPE": 47, "RELAY1_FUNCTION": 48,
    "COMPASS_EXTERNAL": 71, "COMPASS_DEV_ID": 84, "COMPASS_DEV_ID2": 85,
    "COMPASS_DEV_ID3": 86, "BARO1_GND_PRESS": 779, "BARO_ALT_OFFSET": 781,
}
PRESSURES = {
    "BARO1_GND_PRESS": [94502.828125, 101325.0625],
    "BARO2_GND_PRESS": [94502.4765625, 101324.9453125],
}


def wire(directory, stream):
    result = []
    for message in packets(directory / (stream + ".bin.gz")):
        if message.get_type() == "PARAM_VALUE":
            assert (message.get_srcSystem(), message.get_srcComponent()) == (1, 1)
            result.append((message.param_id, message.param_type, message.param_index,
                           message.param_value, message.param_count))
    return result


def numbered_catalog(rows):
    catalog = {}
    for name, kind, index, _, count in rows:
        if index != UNNUMBERED:
            assert count == 1431
            assert catalog.setdefault(name, (kind, index)) == (kind, index), name
    assert len(catalog) == 1431 and {index for _, index in catalog.values()} == set(range(1431))
    return catalog


def check_partial(rows, upstream, log, expected):
    catalog = numbered_catalog(upstream)
    assert set(rows) <= set(upstream)
    assert {row[0] for row in rows} == set(expected)
    assert b"TotalReceived 12 TotalReported 1431" in log
    log_rows = re.findall(rb"got param (\d+) of (\d+) name: (\S+) (\S+)", log)
    rounded = {(name, index, count, float(format(value, ".7g"))) for name, _, index, value, count in rows}
    observed = {(name.decode(), int(index), int(count), float(value)) for index, count, name, value in log_rows}
    assert observed <= rounded
    assert {(name, idx) for name, idx, _, _ in observed if idx != UNNUMBERED} == set(expected.items())
    for name, index in expected.items():
        samples = [row for row in rows if row[0] == name]
        assert catalog[name][1] == index
        assert {row[1] for row in samples} == {catalog[name][0]}
        assert {row[2] for row in samples} == {UNNUMBERED, index}
        values = list(dict.fromkeys(row[3] for row in samples))
        if name in PRESSURES:
            assert values == PRESSURES[name]
            assert all(any(n == name and v == float(format(value, ".7g")) for n, _, _, v in observed)
                       for value in values)
        else:
            assert len(values) == 1, name
    return catalog


def verify():
    directory = LOADING / "handshake"
    staged = wire(directory, "to-client")
    assert len(staged) == 52
    loading = check_partial(staged, wire(directory, "simulator-wire"),
                            (directory / "release.log").read_bytes(),
                            SHARED | {"MOT_PWM_MIN": 843, "MOT_PWM_MAX": 844})

    marks = {}
    for line in (RETRY / "events.txt").read_text().splitlines():
        stamp, label, offset = line.split()
        marks[label] = (int(stamp), int(offset))
    tlog = []
    for us, system, component, msgid, payload in records(gzip.decompress((RETRY / "vehicle.tlog.gz").read_bytes())):
        if msgid == 22:
            assert (system, component) == (1, 1)
            value, count, index, name, kind = VALUE.unpack(payload.ljust(VALUE.size, b"\0"))
            tlog.append((us * 1000, (name.rstrip(b"\0").decode("ascii"), kind, index, value, count)))
    assert Counter(row for _, row in tlog) == Counter(wire(RETRY, "to-client"))
    before, offset = marks["before-retry"]
    gate, _ = marks["after-gate"]
    end, end_offset = marks["settled"]
    partial = [row for timestamp, row in tlog if timestamp < before]
    pending = [row for timestamp, row in tlog if timestamp < gate]
    full = [row for timestamp, row in tlog if gate <= timestamp < end]
    assert (len(partial), len(pending), len(full)) == (54, 66, 1696)
    assert {r[0] for r in partial} == {r[0] for r in pending}
    expected = SHARED | {"BARO2_GND_PRESS": 784, "INS_GYR_ID": 175}
    log = (RETRY / "release.log").read_bytes()
    retry = check_partial(partial, wire(RETRY, "simulator-wire"), log[:offset], expected)
    assert numbered_catalog(full) == retry == loading
    for name in expected:
        values = {v for n, _, i, v, _ in full if n == name and i != UNNUMBERED}
        assert values == {[row[3] for row in partial if row[0] == name][-1]}, name
    completion = log[marks["after-gate"][1]:end_offset]
    assert b"list count 1431, rcvd total 1431 indexseen count 1431" in completion
    print("Loading: 52 frames, 12 named and indexed parameters. Retry: 54 before click, 66 before release.")
    print("After release: 1696 frames through settled, 1431 numbered entries. Both source catalogs agree.")


if __name__ == "__main__":
    verify()
