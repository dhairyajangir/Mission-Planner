"""Check the historical Linux suite, archived assertions, and filtered RTC replay."""
import argparse
import csv
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / "ardupilot-source/ardupilot-master"
SUITE = ROOT / "sitl-evidence/unit-tests"
NAMES = ("AP_RTC.date_field_conversions", "AP_RTC.pre_epoch_rejected")


def passed(log, names):
    for name in names:
        pattern = r"^\[ RUN      \] " + re.escape(name) + r"\n\[       OK \] " + re.escape(name) + r" \(\d+ ms\)$"
        assert re.search(pattern, log, re.M), name


def verify(tars=()):
    build = json.loads((HERE / "build-and-run.json").read_text())
    assert build["board"] == "sitl" and build["exit_code"] == 0 and build["filter"] == ":".join(NAMES)
    binary_hash = "490bb3428162812b018c2e659380505c7dd75d9c07dc192bf149587590272218"
    assert build["executable_sha256"] == binary_hash and build["elf_build_id"] == "ebbc50e805a6ed98299dfbf6a3b254af5c4d26fc"
    for filename, digest in build["source_sha256"].items():
        assert sha256((SRC / filename).read_bytes()).hexdigest() == digest
    pin = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_text())
    assert pin["candidate_commit_from_zip_comment"] == pin["git_tree_response_sha"] == "72b238201f5ea3b556e3809b2ec704fcf701474a"
    assert pin["matched_blobs"] == pin["upstream_blob_count"] == 8461
    source = (SRC / "libraries/AP_RTC/tests/test_rtc.cpp").read_text()
    case = source.split("TEST(AP_RTC, pre_epoch_rejected)", 1)[1].split("}", 1)[0]
    checks = re.findall(r"EXPECT_EQ\((\d+)U, (AP::rtc\(\).date_fields_to_clock_s\(([^)]*)\))\);", case)
    assert [(int(wanted), fields) for wanted, _, fields in checks] == [
        (0, "1969, 11, 31, 23, 59, 59"), (0, "1900, 0, 1, 0, 0, 0"), (0, "1, 0, 1, 0, 0, 0"),
        (0, "1970, 0, 1, 0, 0, 0"), (1, "1970, 0, 1, 0, 0, 1")]
    cases = source.split("TEST(AP_RTC, date_field_conversions)", 1)[1].split("for (const auto &tc", 1)[0]
    valid = re.findall(r"\{\s*(\d+)U,\s*([^}]+?)\s*\}", cases)
    assert len(valid) == 7
    for seconds, fields in valid:
        year, month0, day, hour, minute, sec, weekday = map(int, fields.split(","))
        dt = datetime(year, month0+1, day, hour, minute, sec, tzinfo=timezone.utc)
        assert int(dt.timestamp()) == int(seconds) and dt.isoweekday() % 7 == weekday
    historical = (SUITE / "logs/test_rtc.log").read_text()
    fresh = (HERE / "replay.log").read_text()
    passed(historical, NAMES)
    passed(fresh, NAMES)
    assert "[  PASSED  ] 10 tests." in historical and "[  PASSED  ] 2 tests." in fresh
    with (SUITE / "results.csv").open(newline="") as stream:
        binaries = list(csv.DictReader(stream))
    assert len(binaries) == 70 and all(r["exit_code"] == "0" for r in binaries)
    assert sum(r["binary"] == "test_rtc" for r in binaries) == 1
    with gzip.open(SUITE / "build.log.gz", "rt", errors="replace") as stream:
        assert any("Linking build/linux/tests/test_rtc" in line for line in stream)
    members = json.loads((HERE / "archived-binary-members.json").read_text())
    assert len(members) == 2 and all(r["member_sha256"] == binary_hash and r["bytes"] == build["executable_bytes"] for r in members)
    for path in tars:
        row = next(r for r in members if r["archive_name"] == path.name)
        with path.open("rb") as stream:
            stream.seek(row["data_offset"]-512)
            header = tarfile.TarInfo.frombuf(stream.read(512), "utf8", "strict")
            assert header.name == row["member"] and header.size == row["bytes"]
            content = stream.read(header.size)
        assert sha256(content).hexdigest() == binary_hash and content.startswith(b"\x7fELF")
        assert bytes.fromhex(build["elf_build_id"]) in content
        assert all(expr.encode() in content for _, expr, _ in checks)
    return dict(linux_suite_binaries=70, linux_rtc_cases=10, filtered_replay_cases=2,
                pre_epoch_inputs=3, epoch_boundary_inputs=2, valid_roundtrips=7,
                replay_elf_sha256=binary_hash)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="*", type=Path, help="optional original backup TARs for byte verification")
    print(json.dumps(verify(parser.parse_args().archives), indent=2))
