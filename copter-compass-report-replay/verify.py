"""Verify saved Compass readbacks, optionally repeating the control replay on Windows."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

ZIP_HASH = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
LOG_HASH = "2d83cea11a741ab1d10c91f9592cbd076ffd1960f21103e279bf6fd8e69fc461"
RELEASE = ROOT / "mission-planner-portable.zip"
LOG = ROOT / "sitl-evidence/autotest/Copter-rerun1.log.gz"
ORDERED_REPORT = "case-2-status-10-id-0"


def report_inputs():
    assert hashlib.sha256(LOG.read_bytes()).hexdigest() == LOG_HASH
    study = runpy.run_path(str(ROOT / "copter-compass-calibration-captures/suite_readbacks.py"))
    log = study["test_output"](LOG.name, "SITLCompassCalibration")
    codec = mav.MAVLink(None, srcSystem=1, srcComponent=1)
    result = {}
    cases = log.split("Preparing the vehicle for magcal")[1:]
    for index, case in enumerate(cases, 1):
        failed = re.findall(r"Report: MAG_CAL_REPORT \{([^}\n]+)\}", case)
        passed = re.findall(r"Report: [^\n]+MAG_CAL_REPORT \(id=192\)[^\n]+\n((?:    [^\n]+\n)+)", case)
        for status, group in [(10, failed), (4, passed)]:
            for block in group:
                if status == 10:
                    fields = dict(pair.split(" : ") for pair in block.split(", "))
                else:
                    fields = dict(re.findall(r"^    (\w+): (0x[\da-fA-F]+|[-+.\deE]+)", block, re.M))
                assert set(fields) == set(mav.MAVLink_mag_cal_report_message.fieldnames)
                for key, value in fields.items():
                    if key in {"compass_id", "cal_mask", "cal_status", "autosaved", "old_orientation", "new_orientation"}:
                        fields[key] = int(value, 0)
                    else:
                        fields[key] = float(value)
                message = mav.MAVLink_mag_cal_report_message(**fields)
                assert message.cal_status == status and message.autosaved == 0
                key = f"case-{index}-status-{status}-id-{message.compass_id}"
                assert key not in result
                result[key] = (message, message.pack(codec))
    assert len(result) == 18
    # The final full progress message immediately precedes the first report in the single-sensor case.
    case = cases[1]
    start = case.index("Report: MAG_CAL_REPORT")
    prior, = re.findall(r"AT-0097\.2: Mag CAL progress: MAG_CAL_PROGRESS \{([^}\n]+)\}\nAT-0097\.2: $", case[:start])
    values = {name: ast.literal_eval(value) for name, value in re.findall(r"(\w+) : (\[[^\]]+\]|[^,]+)", prior)}
    assert set(values) == set(mav.MAVLink_mag_cal_progress_message.fieldnames)
    progress = mav.MAVLink_mag_cal_progress_message(**values)
    report = result[ORDERED_REPORT][0]
    assert (progress.compass_id, progress.cal_mask, progress.cal_status, progress.attempt, progress.completion_pct) == (0, 1, 3, 1, 99)
    assert (report.compass_id, report.cal_mask, report.cal_status, report.autosaved) == (0, 1, 10, 0)
    assert mav.enums["MAG_CAL_STATUS"][report.cal_status].name == "MAG_CAL_FAILED_RESIDUALS_HIGH"
    return result, progress


def verify_sources():
    digest = hashlib.sha256()
    with RELEASE.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    assert digest.hexdigest() == ZIP_HASH
    sources = {
        ROOT / "mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigHWCompass2.cs":
            "ad6bc761c70cb1315c8f6df750266db7204b6d1c2b0f0dc1439e0fcd795bae96",
        HERE / "ReportReplay.cs": "1de2f121e7e92ee7f3f7daf53389d3199fa62da520e5dcfbf4cc45c09048eac9",
        ROOT / "ardupilot-source/ardupilot-master/libraries/AP_Compass/CompassCalibrator.h":
            "7e06366bc5b08df06ed78ded02556f70cf56045344e846f7d6c53166d0c3305c",
    }
    for path, expected in sources.items():
        assert hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == expected, path


def replay(reports, progress):
    if os.name != "nt":
        raise SystemExit("A fresh replay requires Windows and its .NET Framework compiler.")
    with tempfile.TemporaryDirectory() as directory, ZipFile(RELEASE) as archive:
        work = Path(directory)
        for name in archive.namelist():
            if "/" not in name and (name.lower().endswith(".dll") or name in ("MissionPlanner.exe", "MissionPlanner.exe.config")):
                archive.extract(name, work)
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "probe.exe.config")
        lines = [f"{key}\t{base64.b64encode(frame).decode()}" for key, (_, frame) in reports.items()]
        progress_frame = progress.pack(mav.MAVLink(None, srcSystem=1, srcComponent=1))
        lines.append("ordered-result\t" + base64.b64encode(reports[ORDERED_REPORT][1]).decode() +
                     "\t" + base64.b64encode(progress_frame).decode())
        (work / "inputs.tsv").write_text("\n".join(lines) + "\n", encoding="ascii")
        compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        refs = ["MissionPlanner.exe", "MAVLink.dll", "MissionPlanner.Controls.dll", "MissionPlanner.Utilities.dll",
                "Interfaces.dll", "System.Drawing.dll", "System.Windows.Forms.dll", str(compiler.parent / "netstandard.dll")]
        subprocess.run([str(compiler), "/nologo", "/out:probe.exe", *["/r:" + name for name in refs],
                        str(HERE / "ReportReplay.cs")], cwd=work, check=True, timeout=45)
        process = subprocess.run([str(work / "probe.exe")], cwd=work, capture_output=True, text=True, timeout=45)
        if process.returncode:
            raise RuntimeError(process.stderr[-3000:])
    rows = {}
    for line in process.stdout.splitlines():
        if not line.startswith("OBS\t"):
            continue
        _, key, value, color, encoded = line.split("\t")
        assert key not in rows
        rows[key] = {"text": base64.b64decode(encoded).decode(), "bar": int(value), "indicator_argb": color}
    ordered = {stage: rows.pop("ordered-" + stage) for stage in ("progress", "result")}
    return {"release_sha256": ZIP_HASH, "suite_log_sha256": LOG_HASH, "controls": rows, "ordered_case_2": ordered}


def verify_controls(observations, reports, progress):
    assert observations["release_sha256"] == ZIP_HASH and observations["suite_log_sha256"] == LOG_HASH
    rows = observations["controls"]
    assert rows.keys() == reports.keys()
    for key, (message, _) in reports.items():
        status = "MAG_CAL_SUCCESS" if message.cal_status == 4 else "10"
        expected = (f"\r\nid:{message.compass_id} x:{message.ofs_x:.1f} y:{message.ofs_y:.1f} "
                    f"z:{message.ofs_z:.1f} fit:{message.fitness:.1f} {status}\n")
        assert rows[key] == {"text": expected, "bar": 100, "indicator_argb": "FF008000"}, key
    ordered = observations["ordered_case_2"]
    progress_text = f"id:{progress.compass_id} {progress.completion_pct}% "
    assert ordered["progress"]["text"] == progress_text + "\r\n"
    assert ordered["progress"]["bar"] == progress.completion_pct
    assert ordered["progress"]["indicator_argb"] == "FFF0F0F0"
    assert ordered["result"] == dict(rows[ORDERED_REPORT], text=progress_text + rows[ORDERED_REPORT]["text"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fresh", action="store_true", help="repeat the component replay on Windows")
    mode.add_argument("--record", action="store_true", help="save fresh Windows control readbacks")
    args = parser.parse_args()
    verify_sources()
    reports, progress = report_inputs()
    saved = HERE / "observations.json"
    if args.fresh or args.record:
        fresh = replay(reports, progress)
        verify_controls(fresh, reports, progress)
        if args.record:
            saved.write_text(json.dumps(fresh, indent=2) + "\n", encoding="utf-8")
        assert fresh == json.loads(saved.read_text(encoding="utf-8"))
        print("Fresh Windows replay matched all 18 single reports and both ordered control readings.")
    verify_controls(json.loads(saved.read_text(encoding="utf-8")), reports, progress)
    print("Verified 18 saved rows against the archive: nine success labels, nine numeric failures, 18 green indicators at 100.")
    print("Case 2: compass 0 progressed to 99 percent before the status-10 result set its bar to 100.")
