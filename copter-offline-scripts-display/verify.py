"""Read the three independent offline DATA/Scripts GUI observations without running a script."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import re
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
CASES=("observed","diagnostic","control")
ZIP_SHA="ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
APP_SHA="a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
SHIPPED_SHA="d6654fcdf1521802d75cd596df2c7285d22e427d2e1356dc265d416e3006221c"
CONTROL_SHA="9341ed91901ef27a5401f52e3e6e2cfe7757110b904d15c79da8198c6339a955"
MESSAGE="Local date/time script control finished"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def crop(case,stage,box):
    with Image.open(HERE/case/f"screen-{stage}.png") as image:
        assert image.size==(1280,800)
        return image.convert("RGB").crop(box)


def verify():
    manifest=json.loads((HERE/"hashes.json").read_text())
    with ZipFile(ROOT/"mission-planner-portable.zip") as archive:
        shipped=archive.read("Scripts/datetime.py")
        assert digest(archive.read("MissionPlanner.exe"))==APP_SHA
    assert digest(shipped)==SHIPPED_SHA and shipped.decode().splitlines()[7]=="print st"
    control=(HERE/"display-control.py").read_bytes()
    assert digest(control)==CONTROL_SHA and control.decode()==f'print("{MESSAGE}")\n'
    extractions=set()
    for case in CASES:
        d=HERE/case
        assert {p.name:digest(p.read_bytes()) for p in d.iterdir() if p.is_file()}==manifest[case]
        inv=json.loads((d/"archive-comparison.json").read_text())
        assert inv["archive_sha256"]==ZIP_SHA and inv["matching"]==inv["release_files"]==1317
        assert inv["changed"]==inv["missing"]==[] and all(s.endswith("MissionPlanner.log") for s in inv["added"])
        extractions.add(inv["extraction"])
        xml=ET.parse(d/"initial-user-config.xml").getroot()
        assert xml.findtext("tabcontrolactions")=="tabScripts" and xml.findtext("DisabledPlugins") and xml.find("AutoConnect") is None
        script="/evidence/display-control.py" if case=="control" else "/opt/mp/Scripts/datetime.py"
        sha=CONTROL_SHA if case=="control" else SHIPPED_SHA
        obs=(d/"observation.log").read_text()
        assert re.findall(r"^\s*(\w+):\s+\d+",obs,re.M)==["lo"]
        for marker in ("Opened DATA with the Scripts tab in its saved tab list","Opened script picker",script+": OK","Clicked Run Script once"):
            assert marker in obs
        assert APP_SHA+"  MissionPlanner.exe" in obs
        capture=(d/"capture.sh").read_text()
        assert "'"+sha+"  "+script+"'" in capture
        assert capture.count('xdotool mousemove --window "$button" 20 8 click 1')==1
        assert ("--trace=" in capture)==(case=="diagnostic")
        assert "Getting Params" not in (d/"windows-settled.txt").read_text()
        picker=(d/"windows-picker.txt").read_text()
        assert re.search(r'^     0x\w+ "Open":',picker,re.M)
        select=(d/"windows-selected.txt").read_text()
        for label in ["Selected Script: "+script,"Script Status: No Script Running","Run Script","Redirect Program Output"]:
            assert '"'+label+'"' in select
        settled=(d/"windows-settled.txt").read_text()
        expected="Finished (or aborted)" if case=="control" else "Running"
        assert '"Script Status: '+expected+'"' in settled and '"Selected Script: '+script+'"' in settled
        assert '"ScriptConsole - Run 0"' in settled
        log=(d/"release.log").read_text(errors="replace")
        assert log.count("Run Script Microsoft.Scripting.Hosting.ScriptScope")==1
        if case=="diagnostic":
            failure='Error running script   File "/opt/mp/Scripts/datetime.py", line 8\n    print st\n          ^\nSyntaxError: invalid syntax'
            assert "Microsoft.Scripting.SyntaxErrorException: invalid syntax" in log
            assert failure in log and log.index("Run Script Microsoft.Scripting.Hosting.ScriptScope")<log.index(failure)
        elif case=="observed":
            assert re.search(r"Run Script Microsoft\.Scripting\.Hosting\.ScriptScope\nCustomMessageBox\.Show",log)
            assert "SyntaxError: invalid syntax" not in log
        else:
            assert "CustomMessageBox.Show" not in log[log.index("Run Script Microsoft.Scripting.Hosting.ScriptScope"):]
    assert len(extractions)==3
    tab=(95,418,380,524)
    for stage in ("selected","result","settled"):
        assert ImageChops.difference(crop("observed",stage,tab),crop("diagnostic",stage,tab)).getbbox() is None
    assert ImageChops.difference(crop("observed","selected",tab),crop("control","selected",tab)).getbbox() is not None
    assert ImageChops.difference(crop("control","result",(22,22,348,295)),crop("control","settled",(22,22,348,295))).getbbox() is not None
    text_area=crop("control","settled",(34,74,244,88))
    assert len(text_area.getcolors(10000))>12
    source=(ROOT/"mission-planner-1.3.83-source/Script.cs").read_text(encoding="utf-8-sig")
    assert "CreateScriptSourceFromFile(filename).Execute(scope)" in source and 'CustomMessageBox.Show("Error running script "' in source
    return {"runs":3,"release_files_matching_each":1317,"stock_exception":"line 8: print st -- SyntaxError: invalid syntax",
            "control_output":MESSAGE,"recorded_case_hashes":{c:len(manifest[c]) for c in CASES}}


if __name__=="__main__":
    print(json.dumps(verify(),indent=2))
