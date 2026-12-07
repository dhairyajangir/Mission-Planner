"""Check archived Copter downlinks and released accelerometer control readbacks."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = runpy.run_path(str(ROOT / "copter-calibration-completion-feedback/verify.py"))
MAV = SOURCE["mav"]
ARCHIVE = ROOT / "mission-planner-portable.zip"
ZIP_HASH = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
NAMES = ("LEVEL", "LEFT", "RIGHT", "NOSEDOWN", "NOSEUP", "BACK")


def messages(case):
    folder = SOURCE["ARCHIVES"] / ("command-ack-calibration_" + case)
    raw = (folder / "to_client_output.bin").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SOURCE["CAPTURES"][case]
    decoder = MAV.MAVLink(None)
    decoder.robust_parsing = True
    frames = decoder.parse_buffer(raw)
    starts = [i for i, f in enumerate(frames) if (f.get_srcSystem(), f.get_srcComponent()) == (1, 1)
              and f.get_type() == "COMMAND_ACK" and f.command == MAV.MAV_CMD_PREFLIGHT_CALIBRATION]
    start, = starts
    assert frames[start].result == (4 if case == "armed_observed" else 0)
    return [(i, f) for i, f in enumerate(frames) if i > start
            and (f.get_srcSystem(), f.get_srcComponent()) == (1, 1)
            and f.get_type() in ("STATUSTEXT", "COMMAND_LONG")]


def fresh(cases):
    if os.name != "nt":
        raise SystemExit("Fresh control replay requires the Windows .NET Framework compiler.")
    with tempfile.TemporaryDirectory() as temp, ZipFile(ARCHIVE) as archive:
        work = Path(temp)
        for name in archive.namelist():
            if "/" not in name and (name.lower().endswith(".dll") or name in ("MissionPlanner.exe", "MissionPlanner.exe.config")):
                archive.extract(name, work)
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "probe.exe.config")
        csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        refs = ["MissionPlanner.exe", "MAVLink.dll", "MissionPlanner.Controls.dll", "MissionPlanner.Utilities.dll",
                "Interfaces.dll", "System.Drawing.dll", "System.Windows.Forms.dll", str(csc.parent / "netstandard.dll")]
        subprocess.run([csc, "/nologo", "/out:probe.exe", *["/r:" + name for name in refs], HERE / "FeedbackReplay.cs"],
                       cwd=work, check=True, timeout=45)
        saved = {}
        for case, packets in cases.items():
            lines = [f"{i}\t{base64.b64encode(msg.get_msgbuf()).decode()}" for i, msg in packets]
            (work / f"input-{case}.tsv").write_text("\n".join(lines), encoding="ascii")
            result = subprocess.run([work / "probe.exe", case], cwd=work, capture_output=True, text=True, timeout=45)
            if result.returncode:
                raise RuntimeError(result.stderr[-3000:])
            states = []
            for line in result.stdout.splitlines():
                if line.startswith("OBS\t"):
                    _, key, button, enabled, active, label = line.split("\t")
                    text = base64.b64decode(label).decode()
                    assert active in ("True", "False") and enabled in ("True", "False")
                    states.append(dict(frame=key, label=text, button=button, enabled=enabled == "True", active=active == "True"))
            saved[case] = states
        return saved


def verify(cases, saved):
    assert saved.keys() == cases.keys()
    for case, packets in cases.items():
        states = saved[case]
        assert [s["frame"] for s in states] == ["initial"] + [str(i) for i, msg in packets]
        state = dict(states[0])
        assert state["label"] == ""
        assert state["enabled"] and state["active"] == (case != "armed_observed")
        assert state["button"] == ("Calibrate Accel" if case == "armed_observed" else "Click when Done")
        for (_, msg), observed in zip(packets, states[1:]):
            state["frame"] = observed["frame"]
            if msg.get_type() == "COMMAND_LONG" and msg.command == MAV.MAV_CMD_ACCELCAL_VEHICLE_POS:
                state["label"] = "Please place vehicle " + NAMES[int(msg.param1) - 1]
            elif msg.get_type() == "STATUSTEXT":
                if "place vehicle" in msg.text.lower() or "calibration" in msg.text.lower():
                    state["label"] = msg.text
                if any(marker in msg.text.lower() for marker in ("calibration successful", "calibration failed")):
                    state.update(button="Done", enabled=False, active=False)
            assert observed == state, (case, state, observed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fresh", action="store_true")
    mode.add_argument("--record", action="store_true")
    args = parser.parse_args()
    release_hash = hashlib.sha256()
    with ARCHIVE.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            release_hash.update(block)
    assert release_hash.hexdigest() == ZIP_HASH
    cases = {case: messages(case) for case in SOURCE["CAPTURES"]}
    assert {case: len(frames) for case, frames in cases.items()} == {"full": 41, "step": 13, "armed_observed": 2}
    output = HERE / "observations.json"
    if args.fresh or args.record:
        observed = fresh(cases)
        verify(cases, observed)
        if args.record:
            output.write_text(json.dumps(observed, indent=2) + "\n", encoding="utf-8")
        assert observed == json.loads(output.read_bytes())
    verify(cases, json.loads(output.read_bytes()))
    print("Verified release callback readbacks in the full, partial and refused calibration captures.")
