"""Compare both analyzer reports by name and check the exact shared input."""
import argparse
from decimal import Decimal
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "sitl-evidence/nonempty-log-probe/converted.log"
OFFICIAL = HERE.parent / "observed/report.xml"
OBSERVED = HERE / "observed/report.xml"


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def rows(report):
    entries = report.findall("results/result")
    indexed = {r.findtext("name"): (r.findtext("status"), r.findtext("message")) for r in entries}
    assert len(indexed) == len(entries) == 17
    return indexed


def parameters(report):
    entries = report.findall("params/param")
    values = {e.attrib["name"]: Decimal(e.attrib["value"]) for e in entries}
    assert len(values) == len(entries) == 1431
    return values


def verify(candidate):
    input_hash = "2a09825386071ec0a636c61edbf6296d10e189fe440835ef253c21063b1d7576"
    assert digest(SOURCE) == input_hash
    assert digest(OFFICIAL) == "d41bf8881256f7f70967c8aefd20614935ac64424c298b7f0496d7a743aa789b"
    assert digest(OBSERVED) == "c93cd66db1bb2ffa47c2bfd9dd4a417defbde453a4fff9325f931fb2de12102b"
    official, adapted = [ET.parse(p).getroot() for p in (OFFICIAL, candidate)]
    for report in (official, adapted):
        assert report.findtext("header/sizelines") == "140847"
        assert Decimal(report.findtext("header/sizekb")) * 1024 == SOURCE.stat().st_size
        assert report.findtext("header/skippedlines") == "0"
        assert report.findtext("header/firmwarehash") == "72b23820"
    assert parameters(official) == parameters(adapted)
    a, b = rows(official), rows(adapted)
    assert a.keys() == b.keys()
    changes = {name: (a[name][0], *b[name]) for name in a if a[name][0] != b[name][0]}
    missing_type = "name 'VehicleType' is not defined"
    assert changes == {
        "Compass": ("GOOD", "UNKNOWN", "'<' not supported between instances of 'float' and 'NoneType'"),
        "Dupe Log Data": ("GOOD", "UNKNOWN", "'float' object cannot be interpreted as an integer"),
        "Parameters": ("FAIL", "UNKNOWN", missing_type),
        "Pitch/Roll": ("GOOD", "UNKNOWN", missing_type),
        "Thrust": ("GOOD", "UNKNOWN", missing_type),
    }
    assert sum(a[name][0] == b[name][0] and a[name][1] != b[name][1] for name in a) == 5
    assert a["Parameters"][1] == "'MAG_ENABLE' not found"
    assert a["Vibration"] == ("UNKNOWN", "No stable LOITER log data found")
    assert b["Vibration"] == ("UNKNOWN", missing_type)
    assert rows(ET.parse(OBSERVED).getroot()) == b
    assert input_hash in (HERE / "observed/runtime.txt").read_text()
    assert (HERE / "observed/stderr.txt").read_bytes() == b""
    print("17 named results, 5 changed statuses, 1,431 matching parameter values, 0 skipped lines")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, default=OBSERVED, nargs="?")
    verify(parser.parse_args().report)
