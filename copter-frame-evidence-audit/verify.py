"""Reconcile the archived simulator frame evidence. No simulator dependencies."""

import argparse
import ast
import csv
import gzip
import hashlib
import io
import json
import re
import struct
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EVIDENCE = ROOT / "sitl-evidence"
INVENTORY = ROOT / "ardupilot-source/ardupilot-master/Tools/autotest/pysim/vehicleinfo.json"
SCRIPTED = {"hexadeca-octa", "hexadeca-octa-cwx", "dotriaconta_octaquad_x"}


def relative(path):
    return path.relative_to(ROOT).as_posix()


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def transcript():
    sections = {}
    active = None
    in_test = False
    with gzip.open(EVIDENCE / "autotest/Copter.log.gz", "rt", errors="replace") as stream:
        for number, line in enumerate(stream, 1):
            if '########## FlyEachFrame (Fly each supported internal frame)' in line:
                assert not in_test, "Repeated FlyEachFrame start before completion"
                in_test = True
                continue
            if not in_test:
                continue
            if 'PASSED: "FlyEachFrame ' in line:
                break
            assert "########## " not in line, "Unexpected test boundary before FlyEachFrame pass"
            match = re.search(r"Testing frame \(([^)]+)\)  -+", line)
            if match:
                active = match[1]
                assert active not in sections
                sections[active] = (number, [])
            if active:
                sections[active][1].append(line)
        else:
            raise AssertionError("Missing suite pass")
    indexed = {r["frame"]: r for r in read_csv(ROOT / "coverage/copter-fly-each-frame.csv")}
    assert set(indexed) == set(sections)
    result = {}
    for name, (number, lines) in sections.items():
        block = "".join(lines)
        skipped = re.search(r"Actually, no I'm not - ([^\r\n]+)", block)
        if skipped:
            assert indexed[name]["outcome"] == "skipped"
            assert skipped[1] == indexed[name]["reason_printed_when_skipped"]
            assert "Motors ARMED" not in block
            result[name] = (number, "skipped", skipped[1])
        else:
            assert indexed[name]["outcome"].startswith("flown")
            for marker in ('bin/arducopter"', "Motors ARMED", "Attained Altitude=",
                           "Waiting RTL to reach Home and disarm", "AP: Disarming motors"):
                assert marker in block, (name, marker)
            if name in SCRIPTED:
                markers = re.findall(r"SCR_ENABLE is now [01]\.000000|Motors ARMED|AP: Disarming motors", block)
                assert markers == ["SCR_ENABLE is now 1.000000", "Motors ARMED",
                                   "AP: Disarming motors", "SCR_ENABLE is now 0.000000"], (name, markers)
            result[name] = (number, "flown", "")
    return result


def firmware(path):
    # FMT identifies each packet's length and VER schema in this individual file.
    with gzip.open(path, "rb") as stream:
        buf = stream.read(1024 * 1024)
    formats = {128: (89, b"FMT", b"", b"")}
    params = {}
    version = None
    offset = 0
    while offset + 89 <= len(buf):
        assert buf[offset:offset + 2] == b"\xa3\x95", (path, offset)
        kind = buf[offset + 2]
        length, name, fmt, columns = formats[kind]
        if kind == 128:
            key, size, label, layout, names = struct.unpack_from("<BB4s16s64s", buf, offset + 3)
            formats[key] = (size, label.rstrip(b"\0"), layout.rstrip(b"\0"), names.rstrip(b"\0"))
        if name == b"VER":
            assert fmt == b"QBHBBBBIZHBBII" and columns.split(b",")[7:10] == [b"GH", b"FWS", b"APJ"]
            git, label, board = struct.unpack_from("<I64sH", buf, offset + 3 + 15)
            build = label.rstrip(b"\0").decode("ascii")
            assert f"({git:08x})" in build, path
            version = (build, board)
        if name == b"PARM":
            assert fmt == b"QNff" and columns == b"TimeUS,Name,Value,Default"
            label, value = struct.unpack_from("<16sf", buf, offset + 11)
            param = label.rstrip(b"\0").decode("ascii")
            if param in ("FRAME_TYPE", "FRAME_CLASS"):
                params[param] = value
        if version and len(params) == 2:
            return version[0], version[1], params
        offset += length
    raise AssertionError(f"Missing version or frame parameters in {path}")


def flight(path, name, success, manifest):
    data = json.loads(path.read_text())
    assert data.get("frame", data.get("variant", "heli")) == name
    assert len(data["logs"]) == 1 and data["stat_before"]["STAT_FLTCNT"] == 0
    entry = data["logs"][0]
    raw = path.with_name(entry["file"])
    digest = hashlib.sha256(raw.read_bytes()).hexdigest()
    assert raw.stat().st_size == entry["gz_bytes"]
    if "gz_sha256" in entry:
        assert digest == entry["gz_sha256"], raw
    else:
        assert re.search(rf"^{re.escape(raw.name)}\s+{raw.stat().st_size} bytes\s+sha256 {digest}$",
                         manifest, re.MULTILINE), raw
    build, board, params = firmware(raw)
    for key, value in params.items():
        if key in data.get("params", {}):
            assert data["params"][key] == value, (path, key)
    assert build == "ArduCopter V4.8.0-dev (15a10bb4)", raw
    notes = data["notes"]
    stats = data["stat_after"]
    assert stats["STAT_FLTCNT"] == int(success)
    if success:
        for marker in ("arm: armed (ack result 0)", "start: mission start accepted (ack result 0)",
                       "Mission: 3 RTL", "disarmed"):
            assert any(marker in line for line in notes), (name, marker)
        assert stats["STAT_FLTTIME"] > 0
    else:
        assert any("PreArm: Motors: Check frame class and type" in line for line in notes)
        assert any("not armed" in line for line in notes)
    return data, build, board, digest, params


def motor_sweeps():
    matched = {}
    for group in ("frame-motor-sweep", "frame-motor-sweep-scripted-and-y4",
                  "frame-motor-sweep-scripted-rerun", "frame-motor-sweep-scripted-rerun2"):
        path = EVIDENCE / group / "frame-sweep-summary.csv"
        for row in read_csv(path):
            if row["expected_known"] == "True":
                count = int(row["motors_tested"])
                assert count == int(row["sequences_matching_source"]) and row["status"] == "ok"
                matched[row["frame"]] = (count, relative(path))
    assert matched.pop("quad:FRAME_TYPE=19")[0] == 4
    return matched


def calibration_fixture(config):
    assert config["external"] and "module load sitl_calibration" in config["extra_mavlink_cmds"]
    assert config.get("model", "calibration") == "calibration"
    run = EVIDENCE / "command-ack-calibration_full"
    summary = run / "summary.json"
    evidence = json.loads(summary.read_text())
    relay = json.loads((run / "relay-result.json").read_text())
    assert relay == evidence["relay"] and relay["case"] == "calibration_full" and not relay["errors"]
    launcher = run / "relay-source.py"
    assert hashlib.sha256(launcher.read_bytes()).hexdigest() == evidence["relay_source_sha256"]
    assert "'--model', 'calibration' if case == 'calibration_full' else 'quad'" in launcher.read_text()
    console = (run / "sitl.log").read_text()
    assert "Starting sketch 'ArduCopter'" in console and f"Connection on serial port {relay['sitl_port']}" in console
    assert [msg["param1"] for msg in evidence["position_responses"]] == list(range(1, 7))
    assert [msg["text"] for msg in evidence["success_messages"]] == ["Calibration successful"]
    assert evidence["heartbeats"] and all(not msg["base_mode"] & 128 for msg in evidence["heartbeats"])

    restart = EVIDENCE / "accel-calibration-reboot"
    result = restart / "result.json"
    reads = json.loads(result.read_text())
    assert "'--model', 'calibration'" in (restart / "readback-source.py").read_text()
    assert reads["binary_sha256"] == relay["binary_sha256"] and not reads["errors"]
    assert reads["original_capture_sha256"] == hashlib.sha256((run / "to_client_output.bin").read_bytes()).hexdigest()
    assert reads["source_storage_sha256"] == hashlib.sha256((run / "eeprom.bin").read_bytes()).hexdigest()
    assert reads["source_storage_sha256"] == reads["copied_storage_sha256"]
    assert reads["copied_storage_sha256"] == hashlib.sha256((restart / "eeprom-before.bin").read_bytes()).hexdigest()
    assert reads["downlink_sha256"] == hashlib.sha256((restart / "downlink.bin").read_bytes()).hexdigest()
    assert len(reads["observed_after_reboot"]) == 14 and reads["observed_after_reboot"] == reads["expected_from_prior_capture"]
    return ";".join(map(relative, (launcher, summary, result)))


def inventory():
    vehicles = json.loads(INVENTORY.read_text())
    frames = vehicles["ArduCopter"]["frames"]
    heli = set(vehicles["Helicopter"]["frames"])
    suite = transcript()
    assert set(suite) == set(frames) and heli == {name for name in frames if name.startswith("heli")}
    test_source = (INVENTORY.parents[1] / "arducopter.py").read_text(encoding="utf-8")
    case, = [node for node in ast.walk(ast.parse(test_source))
             if isinstance(node, ast.FunctionDef) and node.name == "FlyEachFrame"]
    exclusions, = [ast.literal_eval(node.value) for node in case.body if isinstance(node, ast.Assign)
                   and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "known_broken_frames"]
    declared_heli = {name for name, reason in exclusions.items() if reason == "wrong binary, different takeoff regime"}
    skipped_heli = {name for name, (_, outcome, reason) in suite.items()
                    if outcome == "skipped" and reason == "it is known-broken (wrong binary, different takeoff regime)"}
    assert declared_heli - set(frames) == {"heli-compound"}
    assert declared_heli & set(frames) == skipped_heli == heli and len(heli) == 7
    assert exclusions["quad-can"] == "needs CAN periph"
    assert suite["quad-can"][1:] == ("skipped", "it is known-broken (needs CAN periph)")
    assert {name for name, config in frames.items() if config.get("frame_example_script")} == SCRIPTED
    manifest = (EVIDENCE / "aerial-library-evidence/raw-log-manifest.txt").read_text()
    sweep = motor_sweeps()
    assert set(sweep) <= set(frames)
    for script, binary in (("sitl-copter-variants.py", "arducopter"),
                           ("sitl-heli-variants.py", "arducopter-heli"),
                           ("sitl-heli-logged-flight.py", "arducopter-heli")):
        assert f"'build/sitl/bin/{binary}'" in (ROOT / "research-tools" / script).read_text()
    rows = []
    for name in sorted(frames):
        model = frames[name]
        stem = "plus" if name == "+" else name
        group = "copter-variants-scripted" if name in SCRIPTED else "copter-variants"
        if name in heli:
            group = "aerial-library-evidence" if name == "heli" else "heli-variants"
        path = EVIDENCE / group / f"{stem}-logged-flight.json"
        line, outcome, reason = suite[name]
        count, sweep_path = sweep.get(name, ("", ""))
        row = dict(frame=name, pinned_target=model.get("waf_target", ""), model=model.get("model", name),
                   suite_line=line, suite_outcome=outcome, suite_skip_reason=reason,
                   dedicated_summary="", raw_file="", raw_sha256="", firmware="", VER_APJ="",
                   frame_class="", frame_type="", flight_seconds="", first_refused_summary="",
                   first_refused_raw_sha256="", matched_motor_sequences=count, motor_summary=sweep_path,
                   nonflight_fixture_evidence=calibration_fixture(model) if name == "calibration" else "")
        if path.is_file():
            data, build, board, digest, params = flight(path, name, True, manifest)
            assert row["pinned_target"] == ("bin/arducopter-heli" if name in heli else "bin/arducopter")
            row.update(dedicated_summary=relative(path), raw_file=relative(path.with_name(data["logs"][0]["file"])),
                       raw_sha256=digest, firmware=build, VER_APJ=board, frame_class=params.get("FRAME_CLASS", ""),
                       frame_type=params.get("FRAME_TYPE", ""), flight_seconds=int(data["stat_after"]["STAT_FLTTIME"]))
            if name in SCRIPTED:
                first = EVIDENCE / "copter-variants" / path.name
                _, first_build, first_board, first_digest, _ = flight(first, name, False, manifest)
                assert (first_build, first_board) == (build, board)
                row.update(first_refused_summary=relative(first), first_refused_raw_sha256=first_digest)
        rows.append(row)
    return rows


def render(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def verify(record=False):
    rows = inventory()
    suite_only = {r["frame"] for r in rows if not r["raw_file"] and r["suite_outcome"] == "flown"}
    open_frames = {r["frame"] for r in rows if not r["raw_file"] and r["suite_outcome"] == "skipped"}
    assert suite_only == {"quad", "copter-PPP", "copter-periph-compass"}
    assert open_frames == {"IrisRos", "airsim-copter", "calibration", "gazebo-iris", "quad-can", "scrimmage-copter"}
    outputs = Counter(r["suite_outcome"] for r in rows)
    dedicated = [r for r in rows if r["raw_file"]]
    rejected = [r for r in rows if r["first_refused_summary"]]
    assert (len(rows), outputs["flown"], outputs["skipped"], len(dedicated), len(rejected)) == (44, 31, 13, 35, 3)
    assert sum(r["pinned_target"] == "bin/arducopter-heli" for r in dedicated) == 7
    target = HERE / "frames.csv"
    expected = render(rows)
    if record:
        target.write_bytes(expected.encode())
    assert target.read_text(encoding="utf-8") == expected, "Frame index differs from retained evidence"
    return dict(catalog_names=len(rows), suite_flown=outputs["flown"], suite_skipped=outputs["skipped"],
                dedicated_flights=len(dedicated), helicopter_flights=7, archived_refusals=len(rejected),
                raw_hashes_and_versions=len(dedicated) + len(rejected), suite_only=len(suite_only),
                distinct_names_flown=len(dedicated) + len(suite_only), no_matched_flight=len(open_frames),
                named_motor_sweeps=sum(bool(r["matched_motor_sequences"]) for r in rows),
                named_motor_sequence_matches=sum(int(r["matched_motor_sequences"] or 0) for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="regenerate the local frames.csv")
    print(json.dumps(verify(parser.parse_args().record), indent=2))
