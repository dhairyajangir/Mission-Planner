"""Inspect stock Windows ADS-B and Mandatory Hardware controls on a new private desktop."""
import argparse
import ctypes
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid
from zipfile import ZipFile

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ARCHIVE = ROOT / "mission-planner-portable.zip"
PINNED = ("MissionPlanner.exe","MissionPlanner.Controls.dll","MissionPlanner.ArduPilot.dll",
          "MissionPlanner.Comms.dll","MissionPlanner.Utilities.dll","Interfaces.dll","MAVLink.dll",
          "ParameterMetaDataBackup.xml")

class Startup(ctypes.Structure):
    _fields_ = [("cb",W.DWORD),("reserved",W.LPWSTR),("desktop",W.LPWSTR),("title",W.LPWSTR),
                *[(n,W.DWORD) for n in ("x","y","cx","cy","columns","rows","fill","flags")],
                ("show",W.WORD),("reserved2_size",W.WORD),("reserved2",ctypes.c_void_p),
                ("stdin",W.HANDLE),("stdout",W.HANDLE),("stderr",W.HANDLE)]

class Process(ctypes.Structure):
    _fields_ = [("process",W.HANDLE),("thread",W.HANDLE),("pid",W.DWORD),("tid",W.DWORD)]

def private_run(work):
    user=ctypes.WinDLL("user32", use_last_error=True)
    kernel=ctypes.WinDLL("kernel32", use_last_error=True)
    user.CreateDesktopW.argtypes=[W.LPCWSTR,W.LPCWSTR,ctypes.c_void_p,W.DWORD,W.DWORD,ctypes.c_void_p]
    user.CreateDesktopW.restype=W.HANDLE
    user.CloseDesktop.argtypes=[W.HANDLE]
    kernel.CreateProcessW.argtypes=[W.LPCWSTR,W.LPWSTR,ctypes.c_void_p,ctypes.c_void_p,W.BOOL,W.DWORD,
                                    ctypes.c_void_p,W.LPCWSTR,ctypes.POINTER(Startup),ctypes.POINTER(Process)]
    kernel.WaitForSingleObject.argtypes=[W.HANDLE,W.DWORD]
    kernel.GetExitCodeProcess.argtypes=[W.HANDLE,ctypes.POINTER(W.DWORD)]
    kernel.TerminateProcess.argtypes=[W.HANDLE,W.UINT]
    kernel.CloseHandle.argtypes=[W.HANDLE]
    name="mp-adsb-"+uuid.uuid4().hex
    desktop=user.CreateDesktopW(name,None,None,0,0x1ff,None)
    if not desktop:
        raise ctypes.WinError(ctypes.get_last_error())
    pi=Process()
    try:
        si=Startup()
        si.cb=ctypes.sizeof(si)
        si.desktop=name
        exe=str(work/"probe.exe")
        argv=ctypes.create_unicode_buffer(subprocess.list2cmdline([exe,name]))
        if not kernel.CreateProcessW(exe,argv,None,None,False,0x08000000,None,str(work),ctypes.byref(si),ctypes.byref(pi)):
            raise ctypes.WinError(ctypes.get_last_error())
        wait=kernel.WaitForSingleObject(pi.process,75000)
        if wait!=0:
            kernel.TerminateProcess(pi.process,1)
            kernel.WaitForSingleObject(pi.process,5000)
            raise RuntimeError("Private component process failed to exit; wait code "+str(wait))
        status=W.DWORD()
        if not kernel.GetExitCodeProcess(pi.process,ctypes.byref(status)):
            raise ctypes.WinError(ctypes.get_last_error())
        if status.value:
            err=work/"error.txt"
            raise RuntimeError(err.read_text() if err.exists() else "Private process exit "+str(status.value))
    finally:
        if pi.thread: kernel.CloseHandle(pi.thread)
        if pi.process: kernel.CloseHandle(pi.process)
        user.CloseDesktop(desktop)

def transport():
    source=(ROOT/"research-tools/LiveSigningProbe.cs").read_text().split("public static class LiveSigningProbe",1)[0]
    for signature in ("void Write(byte[] buffer, int offset, int count)", "void Write(string value)", "void WriteLine(string value)"):
        assert source.count(signature+" { }")==1
        source=source.replace(signature+" { }",signature+" { WriteCalls++; }")
    return source.replace("readonly MemoryStream input;","public int WriteCalls;\n    readonly MemoryStream input;")

def capture(work):
    compiler=Path(os.environ["WINDIR"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with ZipFile(ARCHIVE) as z:
        for n in z.namelist():
            if "/" not in n and (n.lower().endswith(".dll") or n in ("MissionPlanner.exe","MissionPlanner.exe.config","ParameterMetaDataBackup.xml")):
                (work/n).write_bytes(z.read(n))
    shutil.copyfile(work/"MissionPlanner.exe.config",work/"probe.exe.config")
    (work/"MemorySerial.cs").write_text(transport())
    refs=["Interfaces.dll","MAVLink.dll","MissionPlanner.Comms.dll","MissionPlanner.ArduPilot.dll",
          "MissionPlanner.Utilities.dll","System.Windows.Forms.dll","System.Drawing.dll","System.Xml.Linq.dll",
          "Microsoft.CSharp.dll",str(compiler.with_name("netstandard.dll"))]
    subprocess.run([compiler,"/nologo","/platform:x64","/out:probe.exe",*["/r:"+n for n in refs],
                    work/"MemorySerial.cs",HERE/"PagePaint.cs"],cwd=work,check=True)
    private_run(work)

def summarize(work):
    data={"stages":{}}
    for line in (work/"facts.tsv").read_text(encoding="utf-8-sig").splitlines():
        fields=line.split("\t")
        if fields[0]=="runtime":
            _,arch,clr,runtime,release,backstage=fields
            data["runtime"]=dict(architecture=arch,clr=clr,runtime=runtime,release=release,backstage=backstage)
        elif fields[0]=="stage":
            _,name,ticks,posted,queued,callbacks,width,height,writes=fields
            data["stages"][name]=dict(ticks=int(ticks),posted=int(posted),wm_paint=int(queued),paint_callbacks=int(callbacks),
                width=int(width),height=int(height),writes=int(writes),controls=[])
        else:
            _,stage,name,kind,caption,x,y,w,h,visible,enabled,queued,callbacks=fields
            data["stages"][stage]["controls"].append(dict(name=name,kind=kind,caption=caption,xywh=list(map(int,[x,y,w,h])),
                visible=visible=="True",enabled=enabled=="True",wm_paint=int(queued),paint_callbacks=int(callbacks)))
    for name,stage in data["stages"].items():
        with Image.open(work/(name+"-requested.png")) as image:
            pixels=image.convert("RGB")
            stage["requested_rgb_sha256"]=hashlib.sha256(pixels.tobytes()).hexdigest()
            stage["requested_colors"]=len(pixels.getcolors(pixels.width*pixels.height))
            for control in stage["controls"]:
                x,y,w,h=control["xywh"]
                if w>0 and h>0 and x>=0 and y>=0 and x+w<=pixels.width and y+h<=pixels.height:
                    crop=pixels.crop((x,y,x+w,y+h))
                    control["requested_colors"]=len(crop.getcolors(w*h))
    with ZipFile(ARCHIVE) as z:
        data["release_files"]={n:hashlib.sha256(z.read(n)).hexdigest() for n in PINNED}
    return data

def check(data):
    assert set(data["stages"])=={"mandatory","adsb"}
    assert data["runtime"]["architecture"]=="x64" and data["runtime"]["clr"]=="v4.0.30319"
    for stage in data["stages"].values():
        assert stage["ticks"]==5 and stage["posted"]==1 and stage["writes"]==0
        assert stage["width"]>600 and stage["height"]>400 and stage["requested_colors"]>10
    for stage in data["stages"].values():
        assert stage["wm_paint"]>0 and stage["paint_callbacks"]>0
    def check_label(stage_name, needle, enabled):
        stage=data["stages"][stage_name]
        label,=[c for c in stage["controls"] if c["kind"]=="System.Windows.Forms.Label" and needle in c["caption"]]
        x,y,w,h=label["xywh"]
        assert x>=0 and y>=0 and w>0 and h>0 and x+w<=stage["width"] and y+h<=stage["height"]
        assert label["visible"] and label["enabled"]==enabled and label["requested_colors"]>2
        assert label["wm_paint"]>0 and label["paint_callbacks"]>0
    check_label("mandatory","The following pages are required",True)
    for needle in ("Flight Identification","Aircraft Registration"):
        check_label("adsb",needle,False)
    for needle in ("ADSB Type (ADSB_TYPE)","Enable Avoidance using ADSB (AVD_ENABLE)"):
        check_label("adsb",needle,True)
    pairs=[c for c in data["stages"]["adsb"]["controls"] if c["kind"]=="System.Windows.Forms.ComboBox"]
    assert len(pairs)==2 and all(c["enabled"] and c["caption"]=="Disabled" for c in pairs)
    return data

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--capture",action="store_true")
    group.add_argument("--replay",action="store_true")
    args=parser.parse_args()
    if args.capture or args.replay:
        with tempfile.TemporaryDirectory() as d:
            work=Path(d)
            capture(work)
            data=summarize(work)
            print(data["runtime"], [{k:v for k,v in s.items() if k!="controls"} for s in data["stages"].values()])
            check(data)
            if args.capture:
                for n in ("facts.tsv","mandatory-requested.png","adsb-requested.png"):
                    shutil.copyfile(work/n,HERE/n)
                (HERE/"observations.json").write_text(json.dumps(data,indent=2)+"\n")
            if args.replay:
                previous=json.loads((HERE/"observations.json").read_text())
                assert previous["release_files"]==data["release_files"] and previous["runtime"]==data["runtime"]
                for name,stage in data["stages"].items():
                    assert stage["requested_rgb_sha256"]==previous["stages"][name]["requested_rgb_sha256"]
    frozen=json.loads((HERE/"observations.json").read_text())
    assert check(summarize(HERE))==frozen
    print("Verified private desktop component evidence.")
