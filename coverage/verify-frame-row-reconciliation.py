"""Read retained frame-test evidence and compare the 25 review verdicts with the matrix."""
import csv
import gzip
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent / "sitl-evidence"
SUITE = EVIDENCE / "fly-each-frame-fault"
HELI = EVIDENCE / "heli-variant-inflight-fault"
HELI_NAMES = {"heli", "heli-dual", "heli-quad", "heli-gas", "heli-ddvptail", "heli-ddfptail", "heli-blade360"}
sys.path.insert(0, str(EVIDENCE / "python"))
from pymavlink.dialects.v20 import ardupilotmega as mavlink


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def vehicle_messages(path):
    # The suite file also carries timestamped simulator console bytes. Select
    # only framed, checksum-valid vehicle (1, 1) heartbeat, position and text.
    data = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    header = re.compile(rb"\xfd.{4}\x01\x01[\x00\x21\xfd]\x00\x00|\xfe.{2}\x01\x01[\x00\x21\xfd]", re.DOTALL)
    start = int.from_bytes(data[:8], "big")
    parser = mavlink.MAVLink(None)
    for match in header.finditer(data):
        pos = match.start()
        stamp = int.from_bytes(data[pos - 8:pos], "big")
        if pos < 8 or not start - 1_000_000 <= stamp <= start + 3_600_000_000:
            continue
        v2 = data[pos] == 253
        size = data[pos + 1] + (12 if v2 else 8)
        if v2 and data[pos + 2] & 1:
            size += 13
        msg = parser.decode(bytearray(data[pos:pos + size]))
        assert (msg.get_srcSystem(), msg.get_srcComponent()) == (1, 1)
        yield stamp, msg


def check_suite():
    console = (SUITE / "runner-console.txt").read_text()
    assert "patching file Tools/autotest/arducopter.py" in console and console.strip().endswith("exit 0")
    log = (SUITE / "autotest.log").read_text(errors="replace")
    case = "FlyEachFrame (Fly each supported internal frame)"
    begin = log.index("########## " + case + "  ##########")
    end = log.index('PASSED: "' + case + '"', begin)
    assert "PASSED STEP: test.Copter.FlyEachFrame" in log[end:]
    blocks = re.split(r"(?m)^AT-[\d.]+: ---------- Testing frame \(([^)]+)\)  ----------$", log[begin:end])[1:]
    blocks = list(zip(blocks[::2], blocks[1::2]))
    catalog = rows(HERE / "copter-fly-each-frame.csv")
    assert len(blocks) == len(catalog) == 44
    assert [name for name, _ in blocks] == [r["frame"] for r in catalog]
    reports = [json.loads(s) for s in (SUITE / "fly-each-frame-fault.jsonl").read_text().splitlines()]
    flown = [r["frame"] for r in catalog if r["outcome"].startswith("flown")]
    assert len(set(flown)) == len(flown) == 31 and [r["frame"] for r in reports] == flown
    by_name = {r["frame"]: r for r in reports}
    assert len({r["fault"] for r in reports}) == 1
    skipped = []
    for name, block in blocks:
        if name not in by_name:
            reason, = re.findall(r"Actually, no I'm not - (.*)", block)
            skipped.append(reason)
            assert "FEF-FAULT {" not in block
            continue
        report = by_name[name]
        embedded, = re.findall(r"FEF-FAULT (\{.*\})", block)
        assert json.loads(embedded) == report
        marker = "FEF-FAULT " + name + " inject " + report["fault"]
        stamps = [block.index(s) for s in ("TAKEOFF COMPLETE", marker, "fault active", "watch after clearing",
                                            "Got mode RTL", "Waiting RTL to reach Home and disarm",
                                            "AP: Disarming motors", "FEF-FAULT {")]
        assert stamps == sorted(stamps), name
        altitude = float(re.search(re.escape(marker) + r" at ([\d.]+) m", block).group(1))
        assert altitude == report["alt_at_injection_m"] > 10 and report["mode_at_injection"] == "STABILIZE"
        assert not report["during_fault"]["disarmed_in_window"] and not report["armed_at_end"]
    assert sum("external simulation" in reason for reason in skipped) == 5
    assert sum("different takeoff regime" in reason for reason in skipped) == 7
    assert sum("CAN periph" in reason for reason in skipped) == 1

    # The telemetry has no catalog names. Check the 31 armed intervals in
    # sequence; the per-frame names and condition markers come from the suite.
    flights = 0
    armed = False
    for _, msg in vehicle_messages(next(SUITE.glob("*.tlog.gz"))):
        if msg.get_type() == "HEARTBEAT":
            now_armed = bool(msg.base_mode & 128)
            if now_armed and not armed:
                airborne = returned = disarm_text = False
            if now_armed and msg.custom_mode == 6:
                assert airborne
                returned = True
            if armed and not now_armed:
                assert returned and disarm_text
                flights += 1
            armed = now_armed
        elif armed and msg.get_type() == "GLOBAL_POSITION_INT" and msg.relative_alt > 10000:
            airborne = True
        elif armed and msg.get_type() == "STATUSTEXT" and msg.text == "Disarming motors":
            disarm_text = returned
    assert flights == 31 and not armed


def check_helicopters():
    reports = json.loads((HELI / "results.json").read_bytes())
    summaries = rows(HELI / "summary.csv")
    assert len(reports) == len(summaries) == 7
    assert {r["variant"] for r in reports} == HELI_NAMES
    for report, summary in zip(reports, summaries):
        name = report["variant"]
        assert summary["variant"] == name and summary["model"] == report["model"]
        assert report["model"].split(":")[0] == name
        path = HELI / name
        session = json.loads((path / "events.json").read_bytes())
        assert session["cmd"][session["cmd"].index("--model") + 1] == report["model"]
        events = session["events"]
        result, = [e for e in events if e["event"] == "result"]
        assert all(result[k] == v for k, v in report.items()) and report["result"] == "completed"
        active, = [e for e in events if e["event"] == "phase" and e["phase"].startswith("FAULT ")]
        cleared, = [e for e in events if e["event"] == "phase" and e["phase"].startswith("fault cleared")]
        for phase in (active, cleared):
            readbacks = [e for e in events if e["event"] == "param_set" and e["phase"] == phase["phase"]]
            assert len(readbacks) == 2 and all(e["readback"] == e["sent"] for e in readbacks)
        interval = [e for e in events if e["event"] == "text" and e["phase"] == active["phase"]]
        loss = next(e for e in interval if e["text"].startswith("Potential Thrust Loss"))
        contact = next(e for e in interval if e["text"].startswith("SIM Hit ground"))
        assert active["t"] < loss["t"] < contact["t"] < cleared["t"] < result["t"]
        assert report["armed_end_of_fault_window"] and report["after_clear"]["outcome_45s"] == "disarmed"
        samples = rows(path / "samples.csv")
        prior = [r for r in samples if float(r["t"]) < active["t"]][-1]
        assert prior["armed"] in ("1", "True") and float(prior["alt"]) > 25
        assert float(summary["alt_at_injection_m"]) == report["alt_at_injection_m"] > 25

        # Verify separately recorded link bytes, using event order on this link
        # alone. No subtraction between the observer and packet clocks.
        armed = airborne = False
        witnessed = []
        for _, msg in vehicle_messages(path / "mavlink.tlog"):
            if msg.get_type() == "HEARTBEAT":
                now_armed = bool(msg.base_mode & 128)
                if armed and not now_armed and witnessed:
                    witnessed.append("disarmed")
                armed = now_armed
            elif msg.get_type() == "GLOBAL_POSITION_INT" and armed and msg.relative_alt > 25000:
                airborne = True
            elif msg.get_type() == "STATUSTEXT" and (
                (not witnessed and msg.text == loss["text"]) or
                (witnessed == [loss["text"]] and msg.text == contact["text"])
            ):
                assert armed and airborne
                witnessed.append(msg.text)
        assert witnessed == [loss["text"], contact["text"], "disarmed"] and not armed, name


def check_review():
    review = (HERE / "open-target-review-20de60a8.md").read_text(encoding="utf8")
    verdicts = re.findall(r"(?m)^\| `([^`]+)` \| ([^|]+?) \| (Met|Open) \|", review)
    assert len(verdicts) == len({row_id for row_id, _, _ in verdicts}) == 25
    matrix = {r["row_id"]: r for r in rows(HERE / "matrix.csv")}
    for row_id, target, verdict in verdicts:
        assert matrix[row_id]["target"] == target, row_id
        assert matrix[row_id]["at_target"] == ("yes" if verdict == "Met" else ""), row_id


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    check_suite()
    check_helicopters()
    check_review()
    print("Instrumented FlyEachFrame passed: 31 flights and 13 skips. "
          "Seven helicopter sessions include airborne status, ground contact and later disarm. "
          "All 25 baseline verdicts match the matrix.")
