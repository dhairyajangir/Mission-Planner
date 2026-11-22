"""Verify the stock dependency gate and the original application's archived feedback."""
import argparse
import hashlib
from pathlib import Path
import runpy
from zipfile import ZipFile

from inspect_release import APP, inspect

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ARCHIVE_SHA = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"


def verify(replay):
    archive = ROOT / "mission-planner-portable.zip"
    with archive.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    assert digest.hexdigest() == ARCHIVE_SHA
    with ZipFile(archive) as zipped:
        names = [entry.filename.lower() for entry in zipped.infolist() if not entry.is_dir()]
        assert len(names) == 1317
        assert not any("loganalyzer" in name or Path(name).name == "runner.exe" for name in names)
        assert hashlib.sha256(zipped.read("MissionPlanner.exe")).hexdigest() == APP

    methods = (HERE / "release-methods.txt").read_text(encoding="utf-8")
    if replay:
        assert inspect() == methods
    caller, helper = methods.split("\nSystem.String MissionPlanner.Utilities.LogAnalyzer::CheckLogFile(System.String)\n")
    for instruction in [
        "IL_009c: call System.String MissionPlanner.Utilities.LogAnalyzer::CheckLogFile",
        "IL_00a8: call System.Boolean System.IO.File::Exists(System.String)\nIL_00ad: brfalse.s IL_00e2",
        "IL_00b0: call MissionPlanner.Utilities.LogAnalyzer/analysis MissionPlanner.Utilities.LogAnalyzer::Results",
        "IL_00b5: newobj System.Void MissionPlanner.Controls.LogAnalyzer::.ctor",
        "IL_00c0: callvirt System.Void System.Windows.Forms.Control::Show()",
        'IL_00e2: ldstr "Bad input file"',
    ]:
        assert instruction in caller, instruction
    for instruction in [
        'IL_003d: ldstr "runner.exe"',
        "IL_007f: call System.Boolean MissionPlanner.Utilities.Download::getFilefromNet",
        "IL_008f: call System.Boolean MissionPlanner.Utilities.Download::getFilefromNet",
        "IL_0098: brfalse.s IL_00b8",
        "IL_00b8: ldloc.2\nIL_00b9: call System.Boolean System.IO.File::Exists(System.String)\nIL_00be: brtrue.s IL_00d1",
        'IL_00c0: ldstr "Failed to download LogAnalyzer"',
        'IL_00cb: ldstr ""\nIL_00d0: ret',
        "IL_00d2: call System.Boolean System.IO.File::Exists(System.String)\nIL_00d7: brtrue.s IL_00ea",
        "IL_01a7: callvirt System.Boolean System.Diagnostics.Process::Start()",
        "IL_01bd: callvirt System.Void System.Diagnostics.Process::WaitForExit()",
        'IL_01da: ldstr "Failed to start LogAnalyzer"',
        'IL_01ed: ldstr ".xml"',
    ]:
        assert instruction in helper, instruction

    capture = runpy.run_path(str(ROOT / "gui-original-log-analyzer/verify.py"))["verify"]()
    assert capture["file_picker"] and capture["local_input_bytes"] == 8267692
    assert capture["download_error"] == "Failed to download LogAnalyzer"
    assert capture["follow_up"] == "Bad input file" and not capture["analysis_report_observed"]
    return capture


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay-il", action="store_true")
    verify(parser.parse_args().replay_il)
    print("Confirmed archive, stock method branches and retained full-app feedback. Report display remains open.")
