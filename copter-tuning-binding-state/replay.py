"""Exercise the released tuning page on a synthetic byte-array transport."""
import argparse
import base64
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ARCHIVE=ROOT/"mission-planner-portable.zip"
SOURCE=ROOT/"mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigArduCopter.cs"
RECORD=HERE/"observations.json"
KEY="INS_ACCEL_FILTER"
sys.path.insert(0,str(ROOT/"sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as dialect

FILES=("MissionPlanner.exe","MissionPlanner.ArduPilot.dll","MissionPlanner.Utilities.dll","MissionPlanner.Comms.dll",
       "MissionPlanner.Controls.dll","Interfaces.dll","MAVLink.dll","ParameterMetaDataBackup.xml")

def transport():
    source=(ROOT/"research-tools/LiveSigningProbe.cs").read_text().split("public static class LiveSigningProbe",1)[0]
    source=source.replace("readonly MemoryStream input;","public int WriteCalls;\n    public readonly System.Collections.Generic.List<byte> Sent = new System.Collections.Generic.List<byte>();\n    readonly MemoryStream input;")
    source=source.replace("return (int)(input.Length - input.Position);","return WriteCalls==0 ? 0 : (int)(input.Length-input.Position);")
    source=source.replace("void Write(byte[] buffer, int offset, int count) { }","void Write(byte[] buffer, int offset, int count) { WriteCalls++; Sent.AddRange(buffer.Skip(offset).Take(count)); }")
    for signature in ("void Write(string value)","void WriteLine(string value)"):
        source=source.replace(signature+" { }",signature+' { throw new InvalidOperationException("Unexpected text write"); }')
    return source

def metadata(archive):
    xml=fromstring(archive.read("ParameterMetaDataBackup.xml")).find("ArduCopter2")
    names=set(re.findall(r'"([A-Z][A-Z_0-9]*)"',SOURCE.read_text(encoding="utf-8-sig")))|{""}
    lines=[]
    for name in sorted(names):
        for field in ("DisplayName","Description","Range","Increment","Units","Values","Bitmask","User","ReadOnly","RebootRequired"):
            text=xml.findtext(name+"/"+field,"") if name else ""
            lines.append(name+field+"\t"+base64.b64encode(text.encode()).decode())
    return "\n".join(lines)

def capture():
    compiler=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    codec=dialect.MAVLink(None,srcSystem=1,srcComponent=1)
    reply=codec.param_value_encode(KEY.encode(),21,9,1,0).pack(codec,force_mavlink1=True)
    rows={}
    with tempfile.TemporaryDirectory() as d,ZipFile(ARCHIVE) as z:
        work=Path(d)
        for name in z.namelist():
            if "/" not in name and (name.lower().endswith(".dll") or name in ("MissionPlanner.exe","MissionPlanner.exe.config")):
                (work/name).write_bytes(z.read(name))
        shutil.copyfile(work/"MissionPlanner.exe.config",work/"probe.exe.config")
        (work/"metadata.tsv").write_text(metadata(z),encoding="utf8")
        (work/"MemorySerial.cs").write_text(transport())
        (work/"reply.bin").write_bytes(reply)
        refs=["Interfaces.dll","MissionPlanner.Utilities.dll","MissionPlanner.ArduPilot.dll","MissionPlanner.Comms.dll",
              "MAVLink.dll","System.Windows.Forms.dll","System.Drawing.dll","Microsoft.CSharp.dll",str(compiler.with_name("netstandard.dll"))]
        subprocess.run([compiler,"/nologo","/out:probe.exe",*["/r:"+n for n in refs],work/"MemorySerial.cs",HERE/"TuningBinding.cs"],cwd=work,check=True)
        for case in ("ack","closed","missing"):
            run=subprocess.run([work/"probe.exe",case],cwd=work,capture_output=True,text=True,timeout=40)
            if run.returncode: raise RuntimeError(run.stderr[-2500:])
            phases={}
            for line in run.stdout.splitlines():
                if not line.startswith("OBS\t"): continue
                _,phase,enabled,visible,value,color,cached,count,staged,opened,writes,pending,boxes=line.split("\t")
                phases[phase]=dict(enabled=enabled=="True",visible=visible=="True",value=float(value),color=color,
                    cached=float(cached) if cached else None,pending_edits=int(count),staged=float(staged) if staged else None,
                    open=opened=="True",writes=int(writes),available_reply_bytes=int(pending),boxes=boxes)
            encoded,=[l[5:] for l in run.stdout.splitlines() if l.startswith("SENT\t")]
            frames=dialect.MAVLink(None).parse_buffer(base64.b64decode(encoded)) or []
            packets=[msg.to_dict() for msg in frames]
            rows[case]={"phases":phases,"outgoing":packets,"outgoing_hex":base64.b64decode(encoded).hex()}
        hashes={name:hashlib.sha256(z.read(name)).hexdigest() for name in FILES}
    return dict(cases=rows,reply_hex=reply.hex(),release_files=hashes)

def verify(result):
    with ZipFile(ARCHIVE) as z:
        assert result["release_files"]=={name:hashlib.sha256(z.read(name)).hexdigest() for name in FILES}
    with (ROOT/"sitl-evidence/page-controls/page-controls.csv").open(encoding="utf-8-sig",newline="") as f:
        assert ["ConfigArducopter",KEY,KEY,"numeric-staged","20","21","21","20","21","applied","20","restored"] in list(csv.reader(f))
    cases=result["cases"]
    assert set(cases)=={"ack","closed","missing"}
    for name,case in cases.items():
        parsed=dialect.MAVLink(None).parse_buffer(bytes.fromhex(case["outgoing_hex"])) or []
        assert [packet.to_dict() for packet in parsed]==case["outgoing"]
        rows=case["phases"]
        after=rows["write"]
        assert all(r["visible"] for r in rows.values())
        if name=="missing":
            assert all(not r["enabled"] and r["cached"] is None and r["pending_edits"]==r["writes"]==0 and r["boxes"]=="" for r in rows.values())
        else:
            before=rows["activated"];edit=rows["edited"]
            assert before["enabled"] and before["cached"]==before["value"]==20 and before["pending_edits"]==before["writes"]==0
            assert edit["value"]==edit["staged"]==21 and edit["cached"]==20 and edit["color"]=="FF008000" and edit["pending_edits"]==1 and edit["writes"]==0
        if name=="ack":
            msg,=case["outgoing"]
            assert msg["mavpackettype"]=="PARAM_SET" and msg["param_id"]==KEY and msg["param_value"]==21 and (msg["target_system"],msg["target_component"])==(1,1)
            assert after["cached"]==21 and after["pending_edits"]==0 and after["writes"]==1 and after["boxes"]==""
            assert rows["reactivated"]["value"]==21 and after["color"]=="FF434445"
            assert after["available_reply_bytes"]==0
        else:
            assert case["outgoing"]==[]
        if name=="closed":
            assert after["cached"]==20 and after["staged"]==after["value"]==21 and after["pending_edits"]==1
            assert after["open"] is False and after["writes"]==0 and after["boxes"]=="Error|You are not connected"
            assert after["color"]==rows["reactivated"]["color"]=="FF008000"
            assert rows["reactivated"]["pending_edits"]==0 and rows["reactivated"]["value"]==20
    reply=dialect.MAVLink(None).parse_char(bytes.fromhex(result["reply_hex"]))
    assert reply.get_type()=="PARAM_VALUE" and reply.param_id==KEY and reply.param_value==21

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--capture",action="store_true")
    mode.add_argument("--replay",action="store_true")
    args=parser.parse_args()
    if args.capture or args.replay:
        fresh=capture()
        print(json.dumps(fresh["cases"],indent=2))
        verify(fresh)
        if args.capture:
            RECORD.write_text(json.dumps(fresh,indent=2)+"\n",encoding="utf8")
        else:
            assert fresh==json.loads(RECORD.read_text())
    verify(json.loads(RECORD.read_text()))
    print("Verified three tuning binding cases and the original 20/21/20 readback.")
