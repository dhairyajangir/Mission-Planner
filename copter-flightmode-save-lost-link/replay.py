"""Observe stock Save Modes click feedback with cached slots and a closed memory transport."""
import argparse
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
        "MAVLink.dll", "MissionPlanner.Comms.dll", "Interfaces.dll")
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
        refs = ["Interfaces.dll", "MissionPlanner.Utilities.dll", "MissionPlanner.ArduPilot.dll", "MissionPlanner.Comms.dll", "MAVLink.dll", "System.Drawing.dll", "System.Windows.Forms.dll", "Microsoft.CSharp.dll",
                str(compiler.with_name("netstandard.dll"))]
        subprocess.run([compiler, "/nologo", "/out:probe.exe", *["/r:"+ref for ref in refs],
                        work / "MemorySerial.cs", HERE / "SaveFeedback.cs"], cwd=work, check=True)
        for case in ("unchanged", "changed"):
            run = subprocess.run([work / "probe.exe", case], cwd=work, capture_output=True, text=True, timeout=45)
            if run.returncode:
                raise RuntimeError(run.stderr[-3000:])
            line, = [l for l in run.stdout.splitlines() if l.startswith("OBS\t")]
            _, name, button_before, button_after, opened, writes, cached, selected, box, timeout, incoming = line.split("\t")
            assert name == case
            rows[case] = dict(button_before=button_before, button_after=button_after, port_open=opened=="True",
                              writes=int(writes), cached=cached, selected=selected, message_box=box, timeout=timeout,
                              unread_bytes=int(incoming))
        return {"rows":rows, "assemblies":{n: hashlib.sha256(archive.read(n)).hexdigest() for n in DLLS}}


def verify(record=None):
    result = record if record is not None else json.loads(RECORD.read_text())
    assert set(result["assemblies"]) == set(DLLS)
    with ZipFile(ARCHIVE) as archive:
        for name, digest in result["assemblies"].items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == digest
    assert set(result["rows"]) == {"changed", "unchanged"}
    for case, row in result["rows"].items():
        assert row["button_before"] == "Save Modes"
        assert row["port_open"] is False and row["writes"] == row["unread_bytes"] == 0
        assert row["cached"] == "7,9,6,3,5,0" and row["button_after"] == "Complete"
        assert row["selected"] == ("7,9,6,3,5,0" if case == "unchanged" else "9,9,6,3,5,0")
    assert result["rows"]["unchanged"]["message_box"] == result["rows"]["unchanged"]["timeout"] == ""
    assert result["rows"]["changed"]["message_box"].strip() == "Error|Error setting parameter" and result["rows"]["changed"]["timeout"] == "Timeout on read - setParam FLTMODE1"
    return result["rows"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    option = parser.add_mutually_exclusive_group()
    option.add_argument("--capture", action="store_true")
    option.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.capture or args.replay:
        data = capture()
        print(json.dumps(data["rows"], indent=2))
        verify(data)
        if args.capture:
            RECORD.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
        else:
            assert data == json.loads(RECORD.read_text())
    print(json.dumps(verify(), indent=2))
