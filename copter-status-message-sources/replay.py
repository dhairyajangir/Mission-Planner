"""Replay two recorded simulator streams through the release parser and prototype display state."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TRACE = ROOT / "sitl-evidence/dual-sitl-library-attempt3/downlink.bin"
ARCHIVE = ROOT / "mission-planner-portable.zip"
RECORD = HERE / "observations.json"
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
sys.path.insert(0, str(ROOT / "custom-gcs"))
from pymavlink.dialects.v20 import ardupilotmega as mav
from customgcs.webui import State, StateLink


def digest(data):
    return hashlib.sha256(data).hexdigest()


def component_frames():
    data = bytearray()
    for system in (1, 2):
        for component in (1, 100):
            sender = mav.MAVLink(None, srcSystem=system, srcComponent=component)
            vehicle_type = mav.MAV_TYPE_QUADROTOR if component == 1 else mav.MAV_TYPE_CAMERA
            autopilot = mav.MAV_AUTOPILOT_ARDUPILOTMEGA if component == 1 else mav.MAV_AUTOPILOT_INVALID
            data.extend(sender.heartbeat_encode(vehicle_type, autopilot, 0, 0, mav.MAV_STATE_STANDBY, 3).pack(sender))
            sender.seq += 1
            label = f"Component {system}:{component} ready".encode("ascii")
            data.extend(sender.statustext_encode(mav.MAV_SEVERITY_INFO, label).pack(sender))
    return mav.MAVLink(None).parse_buffer(bytes(data))


def frames(case):
    if case == "component_control":
        return component_frames()
    messages = mav.MAVLink(None).parse_buffer(TRACE.read_bytes())
    if case == "system_one":
        messages = [m for m in messages if m.get_srcSystem() == 1]
    return messages


class ReadOnlyReplay:
    target_system = 1
    target_component = 1

    def __init__(self, messages):
        self.messages = iter(messages)

    def recv_match(self, **options):
        return next(self.messages, None)


def prototype(messages):
    state = State()
    link = StateLink(ReadOnlyReplay(messages), state, "copter")
    for _ in messages:
        link.recv_match()
    return state.snapshot()["texts"]


def capture():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    result = {"input_sha256": digest(TRACE.read_bytes()), "cases": {}, "assemblies": {}}
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(ARCHIVE) as archive:
        work = Path(tmp)
        for name in archive.namelist():
            if "/" not in name and name.lower().endswith((".dll", ".dll.config", "missionplanner.exe.config")):
                (work / name).write_bytes(archive.read(name))
        (work / "probe.exe.config").write_bytes((work / "MissionPlanner.exe.config").read_bytes())
        references = ["MAVLink.dll", "MissionPlanner.ArduPilot.dll", "MissionPlanner.Comms.dll", "System.ValueTuple.dll", "MissionPlanner.Utilities.dll", str(compiler.with_name("netstandard.dll"))]
        subprocess.run([compiler, "/nologo", "/out:probe.exe", *["/r:"+r for r in references], HERE / "StatusHistory.cs"], cwd=work, check=True)
        for name in references[:-1]:
            result["assemblies"][name] = digest((work / name).read_bytes())
        for case in ("mixed", "system_one", "component_control"):
            messages = frames(case)
            # This raw relay capture lacks timestamps. Add deterministic playback timestamps.
            tlog = work / "input.tlog"
            with tlog.open("wb") as out:
                for i, msg in enumerate(messages):
                    out.write((1700000000000000 + 1000*i).to_bytes(8, "big"))
                    out.write(msg.get_msgbuf())
            run = subprocess.run([work / "probe.exe", tlog, work / "texts.tsv"], cwd=work, capture_output=True, timeout=60)
            if run.returncode:
                raise RuntimeError(run.stderr.decode(errors="replace")[-3500:])
            histories = {}
            metadata = {}
            for line in (work / "texts.tsv").read_text(encoding="utf-8-sig").splitlines():
                key, value = line.split("\t", 1)
                if key in ("packets", "selected"):
                    metadata[key] = value
                else:
                    histories.setdefault(key, []).append(value)
            result["cases"][case] = {"library": histories, "metadata": metadata, "prototype": prototype(messages)}
    return result


def verify(record=None):
    record = record if record is not None else json.loads(RECORD.read_text())
    assert record["input_sha256"] == digest(TRACE.read_bytes())
    with zipfile.ZipFile(ARCHIVE) as archive:
        for name, fingerprint in record["assemblies"].items():
            assert digest(archive.read(name)) == fingerprint
    assert set(record["assemblies"]) == {"MissionPlanner.Utilities.dll", "MAVLink.dll", "System.ValueTuple.dll",
                                         "MissionPlanner.Comms.dll", "MissionPlanner.ArduPilot.dll"}
    counts = {}
    for case in ("mixed", "system_one", "component_control"):
        messages = frames(case)
        sources = collections.defaultdict(list)
        events = []
        for msg in messages:
            if msg.get_type() == "STATUSTEXT":
                key = f"{msg.get_srcSystem()}:{msg.get_srcComponent()}"
                sources[key].append(msg.text)
                events.append((key, msg.text))
                if case == "component_control" and msg.get_srcSystem() == 1 and msg.get_srcComponent() != 1:
                    sources["1:1"].append(f"{msg.get_srcComponent()} : {msg.text}")
        result = record["cases"][case]
        assert result["metadata"] == {"selected": "1:1", "packets": str(len(messages))}
        assert result["library"] == dict(sources)
        assert result["prototype"] == prototype(messages) == [text for _, text in events[-15:]]
        counts[case] = dict(messages=len(messages), by_source=dict(collections.Counter(source for source, _ in events)),
                            visible_sources=dict(collections.Counter(source for source, _ in events[-15:])))
    assert record["cases"]["mixed"]["library"]["1:1"] == record["cases"]["system_one"]["library"]["1:1"]
    assert record["cases"]["mixed"]["prototype"] != record["cases"]["system_one"]["prototype"]
    component = record["cases"]["component_control"]
    assert component["library"]["1:1"] == ["Component 1:1 ready", "100 : Component 1:100 ready"]
    assert component["library"]["2:1"] == ["Component 2:1 ready"]
    assert len(component["prototype"]) == 4
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--capture", action="store_true")
    group.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.capture or args.replay:
        result = capture()
        verify(result)
        if args.capture:
            RECORD.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        else:
            assert result == json.loads(RECORD.read_text())
    print(json.dumps(verify(), indent=2))
