"""Inspect activation of the stock Battery Monitor page on an open in-memory stream."""
import argparse
import csv
import xml.etree.ElementTree as ET
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RECORD = HERE / "observations.json"
DLLS = ("MissionPlanner.exe", "MissionPlanner.ArduPilot.dll", "MissionPlanner.Utilities.dll",
        "MAVLink.dll", "MissionPlanner.Comms.dll", "Interfaces.dll", "ParameterMetaDataBackup.xml")
ARCHIVE = ROOT / "mission-planner-portable.zip"


def transport_source():
    source = (ROOT / "research-tools/LiveSigningProbe.cs").read_text(encoding="utf8")
    transport = source.split("public static class LiveSigningProbe", 1)[0]
    for signature in ("void Write(byte[] buffer, int offset, int count)", "void Write(string value)",
                      "void WriteLine(string value)"):
        old = signature + " { }"
        assert transport.count(old) == 1
        transport = transport.replace(old, signature + " { WriteCalls++; }")
    return transport.replace("readonly MemoryStream input;", "public int WriteCalls;\n    readonly MemoryStream input;")


def capture():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    rows = {}
    with tempfile.TemporaryDirectory() as tmp, ZipFile(ARCHIVE) as archive:
        work = Path(tmp)
        for name in archive.namelist():
            if "/" not in name and name.lower().endswith((".dll", "missionplanner.exe", "missionplanner.exe.config")):
                (work / name).write_bytes(archive.read(name))
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "probe.exe.config")
        (work / "MemorySerial.cs").write_text(transport_source(), encoding="utf8")
        xml = ET.fromstring(archive.read("ParameterMetaDataBackup.xml"))
        (work / "values.txt").write_text(xml.findtext("ArduCopter2/BATT_MONITOR/Values"), encoding="utf8")
        refs = ["Interfaces.dll", "MissionPlanner.Utilities.dll", "MissionPlanner.ArduPilot.dll", "MissionPlanner.Comms.dll", "MAVLink.dll", "System.Drawing.dll", "System.Windows.Forms.dll", "Microsoft.CSharp.dll", "log4net.dll",
                str(compiler.with_name("netstandard.dll"))]
        subprocess.run([compiler, "/nologo", "/out:probe.exe", *["/r:"+ref for ref in refs],
                        work / "MemorySerial.cs", HERE / "BatterySelector.cs"], cwd=work, check=True)

        for seq in (("present","absent"), ("absent","present")):
            try:
                run = subprocess.run([work / "probe.exe", *seq], cwd=work, capture_output=True, text=True, timeout=60)
            except subprocess.TimeoutExpired as err:
                raise RuntimeError(str(err.stderr) + str(err.stdout)) from err
            if run.returncode:
                raise RuntimeError(run.stderr[-4000:])
            lines = [line.split("\t") for line in run.stdout.splitlines() if line.startswith("OBS\t")]
            assert len(lines) == len(seq)
            for i, line in enumerate(lines):
                _, step, opened, page, enabled, visible, name, items, index, key, label, calls, boxes, present, requests = line
                assert step == seq[i]
                rows["_then_".join(seq[:i+1])] = dict(opened=opened=="True", page_enabled=page=="True",
                    enabled=enabled=="True", visible=visible=="True", name=name, items=int(items), index=int(index),
                    key=key, label=label, writes=int(calls), boxes=boxes, present=present=="True", requests=requests.split("|") if requests else [])
        return {"rows":rows, "assemblies":{n: hashlib.sha256(archive.read(n)).hexdigest() for n in DLLS}}

def verify(data):
    with ZipFile(ARCHIVE) as archive:
        assert data["assemblies"] == {n: hashlib.sha256(archive.read(n)).hexdigest() for n in DLLS}
    with (ROOT/"sitl-evidence/page-controls-3/page-controls.csv").open(encoding="utf-8-sig",newline="") as f:
        assert ["ConfigBatteryMonitoring","BATT_MONITOR","BATT_MONITOR","combo",
                "4 (Analog Voltage and Current)","Bebop","6","","6","applied","4","restored"] in list(csv.reader(f))
    rows=data["rows"]
    assert set(rows)=={"present","absent","present_then_absent","absent_then_present"}
    for seq,row in rows.items():
        assert row["opened"] and row["visible"] and row["writes"]==0 and row["boxes"]=="", (seq,row)
        assert row["present"] == seq.endswith("present")
        assert row["enabled"] == row["page_enabled"] == (seq=="present")
        if seq.endswith("present"):
            keys = ["BATT_MONITOR"]
            if seq=="present":
                keys.extend(["BATT_AMP_PERVLT","BATT_VOLT_MULT"])
            assert row["requests"] == ["setParam " + key + " not modified as same" for key in keys]
        else:
            assert row["requests"]==[]
        if seq=="absent":
            assert row["index"]==-1 and row["items"]==3 and row["name"]=="CMB_batmontype" and row["key"]==row["label"]==""
        else:
            assert row["key"]=="4" and row["name"]=="BATT_MONITOR" and row["label"]=="Analog Voltage and Current"
            assert row["items"]==22 and row["index"]==2

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--capture",action="store_true")
    mode.add_argument("--replay",action="store_true")
    args=parser.parse_args()
    if args.capture or args.replay:
        data=capture()
        print(json.dumps(data["rows"],indent=2))
        verify(data)
        if args.capture:
            RECORD.write_text(json.dumps(data,indent=2)+"\n",encoding="utf8")
        else:
            assert data==json.loads(RECORD.read_text())
    verify(json.loads(RECORD.read_text()))
    print("Verified four battery monitor activation states and the original connected readback row.")
