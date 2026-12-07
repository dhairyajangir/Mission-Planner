"""Replay two archived Copter logs and compare the battery alert with the monitor sample."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EVIDENCE = ROOT / "sitl-evidence"
SOURCES = ROOT / "ardupilot-source/ardupilot-master"
RECORD = HERE / "observations.json"
CASES = {"threshold_test": "archive-copter-battery-failsafe", "nominal": "archive-copter-flight-3"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_case(directory):
    sys.path.insert(0, str(EVIDENCE / "python"))
    try:
        from pymavlink import mavutil
    finally:
        sys.path.pop(0)
    binary = directory / "logs/00000001.BIN"
    client_path = directory / "results.json"
    client = json.loads(client_path.read_text(encoding="utf8"))
    assert client["passed"] and not client["errors"]
    stream = mavutil.mavlink_connection(str(binary))
    samples, messages, errors, modes, versions = {}, [], [], [], set()
    low_voltage_settings = []
    try:
        while True:
            m = stream.recv_match(type=["BAT", "MSG", "MODE", "ERR", "VER", "PARM"])
            if m is None:
                break
            kind = m.get_type()
            if kind == "BAT":
                assert m.Inst == 0 and m.TimeUS not in samples
                samples[m.TimeUS] = (m.Volt, m.CurrTot, m.RemPct, m.H)
            elif kind == "MSG" and re.fullmatch(r"Battery 1 is (low|critical) .+", m.Message):
                messages.append((m.TimeUS, m.Message))
            elif kind == "MODE":
                modes.append([m.TimeUS, m.ModeNum, m.Rsn])
            elif kind == "ERR":
                errors.append([m.TimeUS, m.Subsys, m.ECode])
            elif kind == "PARM" and m.Name == "BATT_LOW_VOLT":
                low_voltage_settings.append((m.TimeUS, m.Value))
            elif kind == "VER":
                versions.add(m.GH)
    finally:
        stream.close()
    assert versions == {int("72b23820", 16)}
    alerts = []
    for stamp, message in messages:
        volts, consumed, remaining, health = samples[stamp]
        configured = [value for us, value in low_voltage_settings if us < stamp]
        assert configured[0] == 0 and configured[-1] == client["checks"]["raise_threshold"]["confirmed_v"]
        assert volts < configured[-1]
        assert message == f"Battery 1 is low {volts:.2f}V used {consumed:.0f} mAh"
        assert message in client["status_messages"] and "Battery Failsafe" in client["status_messages"]
        assert [stamp, 6, 1] in errors and [stamp, 9, 4] in modes
        alerts.append(dict(time_us=stamp, text=message, volts=volts, consumed_mah=consumed,
                           remaining_pct=remaining, monitor_healthy=health))
    return dict(binary_sha256=client["binary_sha256"], log_sha256=sha(binary), client_sha256=sha(client_path),
                samples=len(samples), healthy_samples=sum(v[3] == 1 for v in samples.values()), alerts=alerts,
                landing_reasons=[reason for _, mode, reason in modes if mode == 9],
                client_battery_messages=[m for m in client["status_messages"] if "battery" in m.lower()])


def observe():
    monitor = SOURCES / "libraries/AP_BattMonitor"
    writer = (monitor / "AP_BattMonitor_Logging.cpp").read_text(encoding="utf8")
    notify = (monitor / "AP_BattMonitor.cpp").read_text(encoding="utf8")
    reasons = (SOURCES / "libraries/AP_Vehicle/ModeReason.h").read_text(encoding="utf8")
    events = (SOURCES / "ArduCopter/events.cpp").read_text(encoding="utf8")
    assert re.search(r"health\s*:\s*_state\.healthy", writer)
    assert re.search(r"voltage\s*:\s*_state\.voltage", writer)
    assert re.search(r"current_total\s*:\s*has_curr \? _state\.consumed_mah : AP_Logger::quiet_nanf", writer)
    assert 'Battery %d is %s %.2fV used %.0f mAh' in notify and "(double)voltage(i), (double)state[i].consumed_mah" in notify
    assert "BATTERY_FAILSAFE = 4" in reasons and "GCS_COMMAND = 2" in reasons
    assert "LogErrorSubsystem::FAILSAFE_BATT, LogErrorCode::FAILSAFE_OCCURRED" in events
    data = {name: read_case(EVIDENCE / d) for name, d in CASES.items()}
    test, nominal = data["threshold_test"], data["nominal"]
    assert test["binary_sha256"] == nominal["binary_sha256"]
    assert test["samples"] == test["healthy_samples"] == 415 and len(test["alerts"]) == 1
    assert nominal["samples"] == nominal["healthy_samples"] == 365
    assert not nominal["alerts"] and not nominal["client_battery_messages"]
    assert test["landing_reasons"] == [4] and nominal["landing_reasons"] == [2]
    return data


def verify():
    data = observe()
    assert data == json.loads(RECORD.read_text(encoding="utf8"))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    if parser.parse_args().record:
        RECORD.write_text(json.dumps(observe(), indent=2) + "\n", encoding="utf8", newline="\n")
    print(json.dumps(verify(), indent=2))
