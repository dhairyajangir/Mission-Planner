"""Check scope coverage, references, and retained results. Opens no vehicle connection."""
from collections import Counter
from datetime import datetime
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITL = ROOT / "sitl-evidence"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def saved(study):
    return runpy.run_path(str(ROOT / study / "verify.py"))["verify"]()


def check_mapping():
    scope = (ROOT / "coverage/copter-scope.md").read_text(encoding="utf8")
    table = scope.split("| Operator workflow |", 1)[1].split("\n\n", 1)[0]
    expected = re.findall(r"(?m)^\| ([^|]+?) \| \[([^\]]+)\]", table)
    doc = (HERE / "README.md").read_text(encoding="utf8")
    sections = re.split(r"(?m)^## (.+)$", doc)[1:]
    assert len(expected) == 11 and sections[::2] == [name for name, _ in expected]
    claims = {r[0] for r in csv.reader((ROOT / "coverage/claims.csv").open(encoding="utf8"))}
    for (_, ledger), section in zip(expected, sections[1::2]):
        assert "ledger:" + ledger in claims
        assert re.findall(r"(?m)^- \*\*(\w+)\.\*\*", section) == ["Observed","Fault","Confirmation","Open"]
        assert len(set(re.findall(r"\]\(([^)]+)\)", section))) >= 3
    for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)", doc):
        path, _, anchor = link.partition("#")
        target = (HERE / path).resolve()
        assert ROOT in target.parents and target.is_file(), link
        if re.fullmatch(r"L[0-9]+", anchor):
            assert 1 <= int(anchor[1:]) <= len(target.read_text(encoding="utf8").splitlines()), link
        elif anchor:
            headings = re.findall(r"^#{1,6} (.+)$", target.read_text(encoding="utf8"), re.M)
            slugs = {re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-") for title in headings}
            assert anchor in slugs, link
    return len(expected)


def check_log_selection():
    folder = SITL / "nonempty-log-probe"
    cases = [
        ("library-list-2.log", 1, 1183744),
        ("download-attempt.log", 2, 5660672),
        ("download-attempt-2.log", 3, 5660672),
        ("download-attempt-3.log", 4, 5660672),
    ]
    transcripts = []
    for filename, count, size in cases:
        data = (folder / filename).read_bytes()
        encoding = "utf-16" if data.startswith(bytes.fromhex("fffe")) else "utf-8"
        lines = data.decode(encoding).splitlines()
        assert [line for line in lines if line.startswith("LOG_LIST_COUNT=")] == [f"LOG_LIST_COUNT={count}"]
        assert [line for line in lines if line.startswith("LOG_ENTRY=")] == [f"LOG_ENTRY=1,{size}"]
        transcripts.append(lines)

    _, stopped, timeout, finished = transcripts
    assert "System.InvalidOperationException: Failed to stop disarmed logging" in stopped
    retries = [line.split("GetLog Retry ")[1].split()[0] for line in timeout if "GetLog Retry " in line]
    assert retries == ["3", "2", "1"] and "System.TimeoutException: Timeout on read - GetLog" in timeout
    assert all(not line.startswith("LOG_DOWNLOAD_BYTES=") for lines in (stopped, timeout) for line in lines)
    payload = (folder / "downloaded.bin").read_bytes()
    assert payload == (folder / "logs/00000001.BIN").read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    assert digest == "80f2d22edb979b0e9fc219da3c2dbc3a0ff4b86a7d8611728276bc5732041d6d"
    size = len(payload)
    full_blocks, tail = divmod(size, 90)
    assert (full_blocks, tail) == (62896, 32)
    block_count = full_blocks + 1
    counters = [
        f"start fillin len {size} count {block_count} datalen {tail}",
        f"set count {block_count}",
        f"count total {block_count}",
        f"totallength {size}",
        f"current length {size}",
    ]
    for lines in (stopped, timeout):
        assert not any(" - start fillin len " in line for line in lines)
    messages = [line.partition(" - ")[2] for line in finished]
    first = messages.index(counters[0])
    assert messages[first:first + len(counters)] == counters
    assert f"LOG_DOWNLOAD_BYTES={size}" in finished[first + len(counters):]
    gui = ROOT / "gui-original-copter-log-browser"
    launcher = (gui / "run.py").read_text(encoding="utf8")
    assert 'SAMPLE = REPO / "sitl-evidence/nonempty-log-probe/downloaded.bin"' in launcher
    assert '"--ro-bind", SAMPLE, "/evidence/downloaded.bin"' in launcher
    assert digest + "  /evidence/downloaded.bin" in (gui / "observation.log").read_text(encoding="utf8")
    assert read_json(SITL / "copter-log-gps-graph/verification.json")["input_sha256"] == digest


def check_pause_report(document, observation):
    section = document.split("## Pause and resume a mission", 1)[1].split("\n## ", 1)[0]
    observed_line = next(line for line in section.splitlines() if line.startswith("- **Observed.**"))
    reports = re.findall(r"\]\(([^)]+/results\.json)\)", observed_line)
    assert len(reports) == 1, "expected one successful client report in the pause observation"
    report = HERE / reports[0]
    assert hashlib.sha256(report.read_bytes()).hexdigest() == observation["client_sha256"], "pause client report identity"
    onboard = report.parent / "logs" / "00000001.BIN"
    assert hashlib.sha256(onboard.read_bytes()).hexdigest() == observation["log_sha256"], "paired onboard log identity"


def compare_mission_observers():
    baseline = ROOT / "gui-original-copter-plan-download"
    write_session = ROOT / "gui-original-copter-plan-upload-readback"
    decoder = runpy.run_path(str(baseline / "verify.py"))
    provenance = read_json(write_session / "home-source-provenance.json")
    firmware = provenance["copter_binary_sha256"]
    seed = hashlib.sha256(decoder["FIXTURE"].read_bytes()).hexdigest()
    for session in (baseline, write_session):
        observation = (session / "observation.log").read_text()
        assert f"{firmware}  /sim/arducopter" in observation and f"{seed}  /sim/eeprom.bin" in observation

    # The baseline verifier confirms its GUI read and independent reply agree, with no upload.
    control = decoder["verify"]()
    assert control["upload_messages"] == 0 and control["independent_count"] == 2
    after = (write_session / "independent.bin").read_bytes()
    assert after != (baseline / "independent.bin").read_bytes()
    frames = decoder["MAV"].MAVLink(None).parse_buffer(after)
    items = [decoder["fields"](m) for m in frames if m.get_type() == "MISSION_ITEM_INT"]
    assert [row["seq"] for row in items] == [0, 1] and all(len(row) == 13 for row in items)
    assert control["items"] == items


def check_sensor_page_traffic():
    records = runpy.run_path(str(ROOT / "gui-original-copter-adsb-display/verify.py"))["records"]
    cases = [
        ("sensors-FjBlM50a", "accel", "compass", "ConfigAccelerometerCalibration Accel Calibration",
         "17c5c9985d37dcf189e796ac14ce1e8f356b98e6aae7827625a888f611c647ae", 19, {0: 19, 111: 2}, {}),
        ("sensors-cQ1U0M9J", "fence-view", "final-hud", "ConfigAC_Fence GeoFence",
         "66cc11c0506e62856bccd173b4a6df646566dbcb5df0ea41397eb0894aa01647", 45,
         {0: 45, 111: 5, 76: 4, 66: 2}, {512: 3, 511: 1}),
    ]
    for case, page, next_page, view, image_sha, seconds, expected_out, expected_commands in cases:
        folder = ROOT / "gui-original-copter-sensors" / case
        assert hashlib.sha256((folder / (page + ".png")).read_bytes()).hexdigest() == image_sha
        assert ("Open MissionPlanner.GCSViews.ConfigurationView." + view) in (folder / "release.log").read_text(encoding="utf8")
        actions = re.findall(r"(?m)^(\S+Z): click \([^)]*\) label ([\w-]+)$", (folder / "observation.log").read_text())
        labels = [name for _, name in actions]
        idx = labels.index(page)
        assert labels[idx + 1] == next_page
        start, end = [int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()) * 1_000_000
                      for ts, _ in actions[idx:idx + 2]]
        assert end - start == seconds * 1_000_000
        recording, = folder.glob("*.tlog.gz")
        outgoing, commands = Counter(), Counter()
        vehicle_heartbeats = []
        for stamp, sender, component, kind, body in records(gzip.decompress(recording.read_bytes())):
            if start <= stamp < end:
                if sender == 255:
                    outgoing[kind] += 1
                    if kind == 76:
                        commands[int.from_bytes(body[28:30], "little")] += 1
                elif (sender, component, kind) == (1, 1, 0):
                    vehicle_heartbeats.append(bool(body[6] & 128))
        assert outgoing == expected_out and commands == expected_commands, page
        assert vehicle_heartbeats == [False] * expected_out[0], page


def check_results():
    check_sensor_page_traffic()
    compare_mission_observers()
    check_log_selection()
    sessions = read_json(SITL / "mavlink-reconnect-probe/summary.json")
    assert len(sessions["sessions"]) == 2 and "AFTER_DROP_BEFORE_CLOSE_OPEN=True" in sessions["verified_probe_lines"]
    assert all(s["requests"] and s["values"] for s in sessions["sessions"])

    mission = saved("gui-original-copter-plan-upload-readback")
    assert mission["mission_item_count"] == 2 and mission["stored_pre_post_field_match"]
    loss = read_json(SITL / "archive-mission-ack-loss/stream-verification.json")
    assert loss["passed"] and loss["dropped_request"]["ack_type"] == 0 and loss["forwarded_ack_types"] == [1]
    assert loss["readback_items"][0]["seq"] == 1
    pause = saved("copter-mission-pause-log-review")
    assert pause["rejected"]["samples"] == 53 and pause["resumed"]["samples"] == 52
    assert not pause["rejected"]["client_passed"] and pause["resumed"]["client_passed"]
    check_pause_report((HERE / "README.md").read_text(encoding="utf8"), pause["resumed"])

    led = saved("gui-original-copter-led-readback")
    assert led["param_set_values"] == led["echo_values"] == [2,3]
    retry = saved("gui-original-copter-param-retry")
    assert (retry["before_retry"], retry["after_retry"]) == (12,1431)
    calibration = read_json(SITL / "command-ack-calibration_full/summary.json")
    assert len(calibration["position_responses"]) == 6 and calibration["success_messages"][0]["text"] == "Calibration successful"
    assert len(read_json(SITL / "accel-calibration-reboot/summary.json")["parameter_values"]) == 14
    refused = read_json(SITL / "command-ack-calibration_armed_observed/summary.json")
    assert refused["calibration_ack"][0]["result"] == 4 and refused["notices"][0]["text"] == "Disarm to allow calibration"

    for case, mode in [("normal",4),("drop_all",0)]:
        observed = read_json(SITL / ("flight-mode-" + case) / "summary.json")
        assert observed["final_observed_mode"] == mode
    mode_folder = ROOT / "gui-original-mono-flight-modes-save-restore-20261122"
    frame_reader = runpy.run_path(str(mode_folder / "verify.py"))["frames"]
    primary = gzip.decompress((mode_folder / "session.tlog.gz").read_bytes())
    states = [(int.from_bytes(body[:4], "little"), bool(body[6] & 128))
              for kind, sender, _, body in frame_reader(primary) if kind == 0 and sender == (1, 1)]
    assert states == [(0, False)] * 754
    for stage in ("initial-modes", "reopened-land", "reopened-circle"):
        tree = (mode_folder / f"windows-{stage}.txt").read_text()
        labels = re.findall(r'^.*?"([^"]+)": \(\)', tree, re.M)
        current = labels.index("Current Mode:")
        assert labels[current + 1] == "Stabilize", stage
    series = []
    for i in range(1,5):
        records = read_json(mode_folder / f"serial1-{i}.json")["records"]
        values = {r["value"] for r in records if r.get("name") == "FLTMODE1"}
        assert len(values) == 1 and all(r["custom_mode"] == 0 and not r["armed"] for r in records if r["kind"] == "HEARTBEAT")
        series.append(values.pop())
    assert series == [7,7,9,7]
    feedback = read_json(ROOT / "copter-flightmode-save-lost-link/observations.json")["rows"]
    assert all(row["button_after"] == "Complete" and row["writes"] == 0 for row in feedback.values())
    assert feedback["changed"]["message_box"] and not feedback["unchanged"]["message_box"]

    fence = read_json(SITL / "command-ack-fence_mavftp_drop_writes/summary.json")
    fields = fence["compared_fields"]
    assert len(fence["dropped"]) == 30 and len(fields) == 10 and len(fence["readback"]) == 4
    assert all(all(a[field] == b[field] for field in fields) for a,b in zip(fence["baseline"],fence["readback"]))
    assert fence["readback"][-1]["param1"] == 15 and fence["replacement_last_radius"] == 25
    reboot = read_json(SITL / "fence-mission-reboot-stable/summary.json")
    assert [(r["mission_type"],r["count"]) for r in reboot["counts"]] == [(0,2),(1,4)]

    health = saved("copter-vehicle-health-reporting")
    assert health["bad_fix_samples_per_core"] == {"nominal":0,"brief":30,"extended":252}
    download = read_json(SITL / "nonempty-log-probe/download-verification.json")
    assert download["byte_identical"] and download["download_bytes"] == 5660672
    assert hashlib.sha256((SITL/"nonempty-log-probe/downloaded.bin").read_bytes()).hexdigest() == download["original_sha256"]
    assert saved("gui-original-copter-log-browser")["gps_samples"] == 391
    recovery = (SITL/"tlog-recovery-probe/probe.log").read_text(encoding="utf-16")
    segment = recovery.split("FIXTURE=bad-then-valid.tlog")[1].split("FIXTURE=")[0]
    assert "LENGTH=0 MESSAGE=0 SYSTEM=0" in segment and "LENGTH=17 MESSAGE=0 SYSTEM=255" in segment

    manager = saved("gui-original-advanced-warnings-route")
    assert manager["release_files"] == 1317
    reopened = saved("gui-original-offline-warning-rule")
    assert reopened["saved_and_reopened_xml_equal"] and reopened["condition"] == "NONE"
    assert reopened["rule_count"] == 1 and reopened["message"] == "Offline rule test"
    load = (ROOT / "warnings-persistence-evidence/load.txt").read_text(encoding="utf8")
    assert "PASS fresh engine loaded one rule automatically" in load
    with (ROOT / "coverage/golden/warnings-threshold.csv").open(encoding="utf8") as src:
        rows = {r["condition"]: r["result"] for r in csv.DictReader(src) if r["value"] == "NaN"}
    assert rows["EQ"] == "False" and rows["NEQ"] == "True"


if __name__ == "__main__":
    count = check_mapping()
    check_results()
    print(f"{count} Copter workflow rows matched; linked evidence and control checks passed.")
