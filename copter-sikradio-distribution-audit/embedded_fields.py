"""Attribute captured embedded radio fields to the release's linked source helpers."""
from collections import Counter
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "mission-planner-1.3.83-source"
CAPTURE = ROOT / "gui-original-copter-sik-radio"
RECORD = HERE / "embedded-fields.tsv"


def extract():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as work, ZipFile(ROOT / "mission-planner-portable.zip") as z:
        temp = Path(work)
        data = z.read("MissionPlanner.exe")
        assert hashlib.sha256(data).hexdigest() == "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
        (temp / "MissionPlanner.exe").write_bytes(data)
        shutil.copyfile(ROOT / "research-tools/Mono.Cecil.dll", temp / "Mono.Cecil.dll")
        subprocess.run([compiler, "/nologo", "/r:Mono.Cecil.dll", "/out:inspect.exe",
                        HERE / "ReadRadioFields.cs"], cwd=temp, check=True)
        return subprocess.check_output([temp / "inspect.exe", temp / "MissionPlanner.exe"],
                                       cwd=temp, text=True)


def verify_fields(replay=False):
    records = RECORD.read_text(encoding="utf-8")
    if replay:
        assert records == extract()
    forms = ET.parse(SOURCE / "MissionPlanner.csproj")
    included = [node.get("Include").replace("\\", "/") for node in forms.findall(".//Compile[@Include]")
                if node.get("Include").startswith("SikRadio\\")]
    assert len(included) == 9 and all((SOURCE / name).is_file() for name in included)
    assert "SikRadio/RFDLib/GUI/Settings.cs" in included and "SikRadio/ISikRadioForm.cs" in included
    lines = records.splitlines()
    assert lines[0].split("\t") == ["page", "MissionPlanner.Radio.Sikradio", "System.Windows.Forms.UserControl",
                                     "SikRadio.ISikRadioForm|System.IDisposable"]
    assert lines[1] == "helper\tRFDLib.GUI.Settings.TLabelEditorPairRegister\tSystem.Object"
    pairs = [line.split("\t")[1:] for line in lines if line.startswith("pair\t")]
    first_offset = int(pairs[0][0][3:], 16)
    last_branch = next(line.split("\t")[1] for line in lines if line.startswith("last_branch_target\t"))
    assert int(last_branch[3:], 16) < first_offset
    last_jump = next(line.split("\t")[1] for line in lines if line.startswith("last_branch\t"))
    assert int(last_jump[3:], 16) < first_offset
    page = (SOURCE / "Radio/Sikradio.cs").read_text(encoding="utf-8-sig")
    registrations = re.findall(r"(_(?:Local|Remote)LabelEditorPairs)\.Add\((\w+), (\w+), (\w+)\);", page)
    assert [tuple(row[1:]) for row in pairs] == registrations
    assert all(term in records for term in ["TOrigLabelEditorPair::.ctor", "TLabelEditorPairRegister::Add",
               "System.Windows.Forms.Control::get_Text()", "System.Windows.Forms.Control::get_Visible()",
               "System.Windows.Forms.Control::get_Name()", "System.Windows.Forms.ToolTip::GetToolTip"])
    res = ET.parse(SOURCE / "Radio/Sikradio.resx")
    xtree = (CAPTURE / "windows-sik-settled.txt").read_text(encoding="utf-8")
    for key in ("NETID", "MAVLINK", "MAX_WINDOW"):
        for prefix in ("", "R"):
            field = prefix + key
            row, = [row for row in pairs if row[3] == field]
            label = res.findtext(f".//data[@name='{row[2]}.Text']/value")
            assert label and len(re.findall('"' + re.escape(label) + '":', xtree)) >= 2
    assert hashlib.sha256((CAPTURE / "sik-settled.png").read_bytes()).hexdigest() == (
        "628ddb28b668ef2fdc019a89cdbfba47e67dee4d9dc6979ad267ef40088d9907")
    assert "Open MissionPlanner.Radio.Sikradio" in (CAPTURE / "release.log").read_text(errors="replace")
    return {"linked_source_files": len(included), "register_calls": dict(Counter(row[1] for row in pairs)),
            "embedded_control": "MissionPlanner.Radio.Sikradio", "included_helper": "TLabelEditorPairRegister"}
