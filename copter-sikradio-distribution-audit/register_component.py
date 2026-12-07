"""Exercise only the released helper with unattached local WinForms controls."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
RECORD = HERE / "register-component.json"
EXE = "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"


def run_component():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as work, ZipFile(HERE.parent / "mission-planner-portable.zip") as zip_file:
        fixture = Path(work)
        binary = zip_file.read("MissionPlanner.exe")
        assert hashlib.sha256(binary).hexdigest() == EXE
        (fixture / "MissionPlanner.exe").write_bytes(binary)
        subprocess.run([compiler, "/nologo", "/r:MissionPlanner.exe", "/r:System.Windows.Forms.dll",
                        "/r:System.Web.Extensions.dll", "/out:probe.exe", HERE / "ProbeRadioRegister.cs"],
                       cwd=fixture, check=True)
        result = json.loads(subprocess.check_output([fixture / "probe.exe"], cwd=fixture, text=True))
    return {"release_exe_sha256": EXE, "observed": result}


def verify_component(replay=False):
    record = json.loads(RECORD.read_bytes())
    if replay:
        assert record == run_component()
    assert record["release_exe_sha256"] == EXE
    obj = record["observed"]
    assert obj["assembly"] == "MissionPlanner" and obj["register"] == "RFDLib.GUI.Settings.TLabelEditorPairRegister"
    assert obj["moduleId"] == "b0e70e19-ad56-4dc7-bb0b-8e33a4ca21c0"
    assert obj["openForms"] == 0
    for field in ("presentReserved", "incompatibleReturnedNull", "sameEditor", "depleted", "repopulated",
                  "resetClearedPool", "availableAgain"):
        assert obj[field] is True
    assert obj["before"] == {"label": "Net ID", "editor": "NETID", "labelVisible": True,
                             "editorVisible": False, "tooltip": "Original help"}
    assert obj["reused"] == {"label": "Alternate label", "editor": "ALT", "labelVisible": True,
                             "editorVisible": True, "tooltip": "Alternate label"}
    assert obj["restored"] == {**obj["before"], "labelVisible": False}
    return obj
