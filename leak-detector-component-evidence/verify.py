"""Verify the actual library inputs, linked probe, symbols and recorded water-sensor outcomes."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LIB = ROOT / "ardupilot-source/ardupilot-master/libraries/AP_LeakDetector"


def verify(replay=False):
    record = json.loads((HERE / "build.json").read_text())
    commit = "72b238201f5ea3b556e3809b2ec704fcf701474a"
    provenance = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_text())
    assert record["pinned_commit"] == commit == provenance["git_tree_response_sha"]
    assert record["target"] == "x86_64-linux-gnu" and record["exit_code"] == 0
    checked_files = {
        "pinned-tree.txt": "9d3756cc41364979c7ca77016afdd73c40893983bbb3f2d450a5465a761fabdf",
        "harness.cpp": "b25d817be8628d66cbb991e3d6d9c2b5bbf11a1d9a691de55a8302c2c847cd91",
        "include/AP_Param/AP_Param.h": "d52dc8279f9664607dd5d0022884f5b3acb92ada1083b66e07a05faed75f3772",
        "include/AP_HAL/AP_HAL.h": "9191c7002505b5bda7c026808b60bf94894b31fb48b7d6def7254710ce9b29dd",
    }
    for name, expected in checked_files.items():
        assert hashlib.sha256((HERE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == expected
    tree = {}
    for entry in (HERE / "pinned-tree.txt").read_text().splitlines():
        mode, kind, object_id, path = entry.split()
        assert mode == "100644" and kind == "blob"
        name = Path(path).name
        blob = (LIB / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha1(b"blob " + str(len(blob)).encode() + b"\0" + blob).hexdigest() == object_id
        tree[name] = object_id
    assert tree == record["library_git_blobs"] and len(tree) == 8
    data = gzip.decompress((HERE / "probe.bin.gz").read_bytes())
    assert data[:4] == b"\x7fELF" and hashlib.sha256(data).hexdigest() == record["exe_sha256"] == "72df7f7d57e0a4e96ec636fdd002bd8ecd55929febb0887c1f607991fb717bff"
    symbols = (HERE / "defined-symbols.txt").read_text().splitlines()
    for obj, method in [("AP_LeakDetector", "AP_LeakDetector::update()"),
                        ("AP_LeakDetector_Analog", "AP_LeakDetector_Analog::read()"),
                        ("AP_LeakDetector_Digital", "AP_LeakDetector_Digital::read()"),
                        ("harness", "AP_HAL::millis()"), ("harness", "AP_HAL::AnalogSource::voltage_average()")]:
        assert any(line.startswith(obj + ".o\t") and line.endswith(" T " + method) for line in symbols)
    with (HERE / "observed.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [row["sample"] for row in rows] == [
        "digital dry", "digital wet", "digital dry held", "digital dry clear",
        "analog threshold dry", "analog wet", "analog unavailable held", "analog unavailable clear",
        "analog available wet", "analog dry clear"]
    assert [int(row["reported"]) for row in rows] == [0, 1, 1, 0, 0, 1, 1, 0, 1, 0]
    assert [int(row["digital_level"]) for row in rows[:4]] == [0, 1, 0, 0]
    assert [int(row["time_ms"]) for row in rows] == [4000,4100,7099,7100,8000,8100,11099,11100,11200,14200]
    assert [int(row["digital_reads"]) for row in rows] == [1,2,3,4,4,4,4,4,4,4]
    assert all(row["digital_reads"] == row["mode_calls"] for row in rows)
    assert [float(row["analog_volts"]) for row in rows[4:]] == [2.0,2.25,2.25,2.25,2.25,1.0]
    assert [int(row["analog_available"]) for row in rows[4:]] == [1,1,0,0,1,1]
    assert [int(row["pin_attempts"]) for row in rows[4:]] == [1,2,3,4,5,6]
    assert [int(row["analog_reads"]) for row in rows[4:]] == [1,2,2,2,3,4]
    if replay:
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "probe"
            exe.write_bytes(data)
            exe.chmod(0o700)
            observed = subprocess.check_output([exe], text=True, timeout=10)
            assert observed == (HERE / "observed.csv").read_text()
    return {"library_blobs": len(tree), "samples": len(rows), "digital_reads": 4, "analog_reads": 4,
            "unavailable_analog_samples": 2, "held_at_ms": 2999, "cleared_at_ms": 3000}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="also execute the retained x86-64 Linux probe")
    print(json.dumps(verify(parser.parse_args().replay), indent=2))
