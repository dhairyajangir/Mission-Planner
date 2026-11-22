"""Inspect release metadata only. Never load or instantiate a Mission Planner page."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile
from PIL import Image

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
SOURCE=ROOT/"mission-planner-1.3.83-source/GCSViews/InitialSetup.cs"
CAPTURE=ROOT/"gui-original-advanced-warnings-route/recovered"
RECORD=HERE/"release-il.txt"
FILES=("MissionPlanner.exe","MissionPlanner.Utilities.dll")

def inspect():
    csc=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as d, ZipFile(ROOT/"mission-planner-portable.zip") as z:
        tmp=Path(d)
        for n in FILES: (tmp/n).write_bytes(z.read(n))
        shutil.copyfile(ROOT/"research-tools/Mono.Cecil.dll",tmp/"Mono.Cecil.dll")
        subprocess.run([csc,"/nologo","/r:Mono.Cecil.dll","/out:read.exe",HERE/"Registration.cs"],cwd=tmp,check=True)
        return subprocess.check_output([tmp/"read.exe",*FILES],cwd=tmp,text=True)

def check(text):
    with ZipFile(ROOT/"mission-planner-portable.zip") as z:
        assert hashlib.sha256(z.read(FILES[0])).hexdigest()=="a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
        assert hashlib.sha256(z.read(FILES[1])).hexdigest() in (HERE/"hashes.txt").read_text()
    assert all("TYPE MissionPlanner.GCSViews.ConfigurationView."+name+" :" in text for name in ("ConfigAdvanced","ConfigTerminal","ConfigREPL"))
    reg=text.split("REGISTRATION ",1)[1].split("METHOD ",1)[0]
    lines=reg.splitlines()
    def index(token):
        return next(i for i,l in enumerate(lines) if token in l)
    gates=[index(token) for token in ("get_isAdvancedMode","ldtoken MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced",
        "get_displayTerminal","ldtoken MissionPlanner.GCSViews.ConfigurationView.ConfigTerminal",
        "get_displayREPL","ldtoken MissionPlanner.GCSViews.ConfigurationView.ConfigREPL")]
    assert gates==sorted(gates)
    for i in (gates[0],gates[2],gates[4]):
        assert "brfalse" in lines[i+1]
    assert re.search(r'ldstr "Terminal"\nIL_[a-f0-9]+: ldc.i4.1',reg)
    assert re.search(r'ldstr "Script REPL"\nIL_[a-f0-9]+: ldarg.0\nIL_[a-f0-9]+: call.*::get_isConnected',reg)
    before=text.split("PRESET Basic")[0]
    assert "get_BaseStream()" in before and "get_IsOpen()" in before and "::AddPage(" in before
    for name,expected in (("Basic",(0,0,1)),("Advanced",(1,1,1))):
        body=text.split("PRESET "+name)[1].split("PRESET")[0]
        for prop,value in zip(("isAdvancedMode","displayTerminal","displayREPL"),expected):
            assert re.search(r"ldc\.i4\."+str(value)+r"\nIL_[a-f0-9]+: call\S* .*::set_"+prop,body)
    source=SOURCE.read_text(encoding="utf-8-sig")
    assert 'get { return MainV2.comPort.BaseStream.IsOpen; }' in source
    for name,expr,label in (("ConfigTerminal","true","Terminal"),("ConfigREPL","isConnected","Script REPL")):
        assert 'AddBackstageViewPage(typeof('+name+'), "'+label+'", '+expr+', adv);' in source
    with Image.open(CAPTURE/"screen-advanced.png") as image:
        terminal=image.convert("RGB").crop((86,299,258,329))
        assert hashlib.sha256(terminal.tobytes()).hexdigest()=='003901b1a38da55c86ee608720877d4ab4f3b4533ff929c159028cc9c8186907'
    tree=(CAPTURE/"windows-advanced.txt").read_text()
    assert re.search(r'"\s+Terminal": \(\)\s+\d+x\d+',tree) and "Script REPL" not in tree and '">> Advanced"' in tree
    assert re.search(r'"\s+Terminal": \(\)\s+172x30\+0\+150\s+\+86\+299',tree)
    assert "ConfigAdvanced" in (CAPTURE/"release.log").read_text(encoding="utf8",errors="replace")
    profile=(CAPTURE/"initial-user-config.xml").read_text()
    assert "<displayview" not in profile.lower()
    inventory=json.loads((CAPTURE/"archive-comparison.json").read_text())
    assert inventory["matching"]==inventory["release_files"]==1317
    return {"terminal_disconnected_menu": bool(re.search(r'"\s+Terminal":', tree)),
            "repl_disconnected_menu": "Script REPL" in tree}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    modes=p.add_mutually_exclusive_group()
    modes.add_argument("--capture",action="store_true");modes.add_argument("--replay",action="store_true")
    args=p.parse_args()
    if args.capture:
        with ZipFile(ROOT/"mission-planner-portable.zip") as z:
            (HERE/"hashes.txt").write_text("".join(n+" "+hashlib.sha256(z.read(n)).hexdigest()+"\n" for n in FILES))
        RECORD.write_text(inspect(),encoding="utf8")
    if args.replay: assert inspect()==RECORD.read_text()
    print(check(RECORD.read_text()))
