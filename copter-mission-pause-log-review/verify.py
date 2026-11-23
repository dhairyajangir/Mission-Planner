"""Measure the paired Copter pause logs and distinguish a separate successful resume."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ARCHIVES = ROOT / "sitl-evidence"
CASES = {"rejected": "archive-copter-mission-resume", "resumed": "archive-copter-mission-loiter-centered"}
RECORD = HERE / "observations.json"


def inspect_case(label, archive, pause_mode=5):
    sys.path.insert(0, str(ARCHIVES / "python"))
    try:
        from pymavlink import mavutil
    finally:
        sys.path.pop(0)
    log = archive / "logs/00000001.BIN"
    client = json.loads((archive / "results.json").read_text(encoding="utf8"))
    messages, modes, positions, disarms = [], [], [], []
    initial_items = {}
    versions = set()
    stream = mavutil.mavlink_connection(str(log))
    try:
        while True:
            m = stream.recv_match(type=["POS", "MODE", "MSG", "ARM", "VER", "CMD"])
            if m is None:
                break
            kind = m.get_type()
            if kind == "POS":
                positions.append((m.TimeUS, m.RelHomeAlt))
            elif kind == "MODE":
                modes.append((m.TimeUS, m.ModeNum))
            elif kind == "MSG":
                messages.append((m.TimeUS, m.Message))
            elif kind == "ARM" and m.ArmState == 0:
                disarms.append(m.TimeUS)
            elif kind == "VER":
                versions.add(m.GH)
            elif kind == "CMD":
                fields = [getattr(m, key) for key in ("CTot", "CNum", "CId", "Prm1", "Prm2", "Prm3", "Prm4",
                                                     "Lat", "Lng", "Alt", "Frame")]
                initial_items.setdefault(m.CNum, (m.TimeUS, fields))
    finally:
        stream.close()
    assert client["checks"]["pause_mode"] == {"passed": True, "mode": pause_mode}
    start, = [t for t, mode in modes if mode == pause_mode]
    assert versions == {int("72b23820", 16)}
    assert sorted(initial_items) == [0, 1, 2, 3]
    assert all(stamp < start and fields[0] == 4 for stamp, fields in initial_items.values())
    items = [initial_items[i][1] for i in sorted(initial_items)]
    assert client["checks"]["upload"] == {"passed": True, "ack": 0, "sent": [0, 1, 2, 3]}
    sequence = [e["seq"] for e in client["events"] if e["type"] == "MISSION_CURRENT" and e["phase"] == "pause"]
    assert sequence and set(sequence) == {2}
    contacts = [t for t, msg in messages if msg.startswith("SIM Hit ground")]
    rejected = [t for t, msg in messages if msg == "Auto: Missing Takeoff Cmd"]
    resumed = [t for t, mode in modes if mode == 3 and t > start]
    if label == "rejected":
        end, = rejected
        assert not resumed and start < contacts[0] < end < disarms[0] and not client["passed"]
        assert "Auto: Missing Takeoff Cmd" in client["status_messages"]
    else:
        end, = resumed
        assert not rejected and start < end < contacts[0] < disarms[0] and client["passed"]
        assert client["checks"]["mission_progress"]["current_sequences"][:2] == [2, 3]
    segment = [(t, alt) for t, alt in positions if start <= t <= end]
    assert segment and segment[0][0] - start < 150_000 and end - segment[-1][0] < 150_000
    return dict(mission_sha256=hashlib.sha256(json.dumps(items, separators=(",", ":")).encode()).hexdigest(),
                paused_sequence_observations=len(sequence), binary_sha256=client["binary_sha256"], log_sha256=hashlib.sha256(log.read_bytes()).hexdigest(),
                client_sha256=hashlib.sha256((archive / "results.json").read_bytes()).hexdigest(),
                start_us=start, end_us=end, ground_contact_us=contacts[0], disarm_us=disarms[0], samples=len(segment),
                first_sample=segment[0][1], last_sample=segment[-1][1], minimum_m=min(a for _, a in segment),
                maximum_m=max(a for _, a in segment), client_passed=client["passed"])


def observe():
    data = {k: inspect_case(k, ARCHIVES / archive) for k, archive in CASES.items()}
    assert data["rejected"]["binary_sha256"] == data["resumed"]["binary_sha256"]
    assert data["rejected"]["mission_sha256"] == data["resumed"]["mission_sha256"]
    return data


def check_client_observations(onboard):
    # Client seconds are reported to three decimal places; vehicle timestamps have a separate origin.
    expected = {
        "rejected": (51560, 76974, False, 21, 51805, 56803, 246, 252, 5247067),
        "resumed": (51597, 56850, True, 20, 51840, 56594, 246, 256, 5252065),
    }
    for case, archive in CASES.items():
        client = json.loads((ARCHIVES / archive / "results.json").read_text(encoding="utf8"))
        events = client["events"]
        loiter, = [e for e in events if e["type"] == "LOITER_observed"]
        auto, = [e for e in events if e["type"] == "AUTO_resumed"]
        assert loiter["observed"] is True
        assert client["checks"]["resumed_mode"]["passed"] == auto["observed"]
        assert [name for name, result in client["checks"].items() if "ack" in result] == ["upload"]
        assert all(e["type"] != "COMMAND_ACK" for e in events)
        paused = [e for e in events if e.get("phase") == "pause" and e["type"] == "MISSION_CURRENT"]
        assert [e["seq"] for e in paused] == client["checks"]["paused_sequence"]["sequences"] == [2] * len(paused)
        milliseconds = [round(e["seconds"] * 1000) for e in paused]
        gaps = [b - a for a, b in zip(milliseconds, milliseconds[1:])]
        observed = (round(loiter["seconds"] * 1000), round(auto["seconds"] * 1000), auto["observed"],
                    len(paused), milliseconds[0], milliseconds[-1], min(gaps), max(gaps),
                    onboard[case]["end_us"] - onboard[case]["start_us"])
        assert observed == expected[case], (case, observed)
        after = [e for e in events if e.get("phase") == "after_resume"]
        if not auto["observed"]:
            assert not after and "Mode change to Auto failed: init failed" in client["status_messages"]
            assert any("resumed AUTO not observed" in text for text in client["errors"])
            continue
        current = [e for e in after if e["type"] == "MISSION_CURRENT"]
        first_three = next(i for i, e in enumerate(current) if e["seq"] == 3)
        assert (current[first_three - 1]["seq"], current[first_three - 1]["seconds"]) == (2, 70.843)
        assert current[first_three]["seconds"] == 71.096
        assert [(e["seq"], e["seconds"]) for e in after if e["type"] == "MISSION_ITEM_REACHED"] == [(2, 70.978)]


def verify():
    data = observe()
    assert data == json.loads(RECORD.read_text(encoding="utf8"))
    check_client_observations(data)
    brake = inspect_case("resumed", ARCHIVES / "archive-copter-mission-resume-2", pause_mode=17)
    assert brake["log_sha256"] == "c747c074e7209926a2fcf665f20683f895a98bb110921ea8708a106d203a2035"
    assert brake["client_sha256"] == "6ce7e197550c29815d517260a87feb335d8c9385a20b58447de359501224d5b5"
    assert brake["binary_sha256"] == data["resumed"]["binary_sha256"]
    assert (brake["start_us"], brake["end_us"]) == (50689716, 55939282)
    assert brake["samples"] == 52 and brake["paused_sequence_observations"] == 20
    assert (round(brake["minimum_m"], 3), round(brake["maximum_m"], 3)) == (4.958, 5.069)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    if parser.parse_args().record:
        RECORD.write_text(json.dumps(observe(), indent=2) + "\n", encoding="utf8", newline="\n")
    print(json.dumps(verify(), indent=2))
