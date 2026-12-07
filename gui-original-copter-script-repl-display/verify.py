"""Verify the stock page activation, retained display surfaces and all telemetry before teardown."""
from collections import Counter
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys

from PIL import Image, ImageChops

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
PANE=(260,152,1160,665)
DECODER=runpy.run_path(str(ROOT/"gui-original-copter-plan-download/verify.py"))


def utc(text):
    return datetime.fromisoformat(text.replace("Z","+00:00")).timestamp()


def collect():
    archive=json.loads((HERE/"archive-comparison.json").read_text())
    assert archive["matching"]==archive["release_files"]==1317 and not archive["missing"] and not archive["changed"]
    assert archive["archive_sha256"]=="ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    obs=(HERE/"observation.log").read_text()
    assert re.findall(r"^\s*(\w+):\s+\d+",obs,re.M)==["lo"]
    assert "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in obs
    clicks=re.findall(r"^(\S+Z) click (.*)$",obs,re.M)
    assert len(clicks)==3 and [re.sub(r" \d+$","",s) for _,s in clicks]==["SETUP","Advanced menu","Script REPL menu"]
    end=re.search(r"^(\S+Z) capture with REPL selected before termination$",obs,re.M)[1]
    a=(HERE/"actions.sh").read_text()
    assert (HERE/"capture.sh").read_text().endswith(a)
    assert re.findall(r"^xdotool .*click.*$",a,re.M)==["xdotool mousemove 207 116 click 1",
        'xdotool mousemove --window "$found" 42 12 click 1','xdotool mousemove --window "$found" 44 12 click 1']
    assert not re.search(r"^xdotool (?:key|type)",a,re.M)
    before=(HERE/"before-termination.log").read_bytes()
    full=(HERE/"release.log").read_bytes()
    assert full==before
    lines=before.decode("utf-8",errors="replace").splitlines()
    assert any("TotalReceived 1431 TotalReported 1431" in s for s in lines)
    def where(marker):
        return [i+1 for i,s in enumerate(lines) if marker in s]
    adv,=where("Open MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced Advanced")
    repl,=where("Open MissionPlanner.GCSViews.ConfigurationView.ConfigREPL Script REPL")
    enter,=where("ENTER: MissionPlanner.GCSViews.ConfigurationView.ConfigREPL:Activate ")
    leave,=where("LEAVE: MissionPlanner.GCSViews.ConfigurationView.ConfigREPL:Activate ")
    assert adv<repl<enter<leave
    assert not any(s.startswith("Open ") for s in lines[repl:])
    assert not re.search(rb"(?:ENTER|LEAVE): MissionPlanner\.(?:GCSViews\.ConfigurationView\.ConfigREPL:Deactivate|ArduPilot\.AP_REPL:(?:Start|Stop)) ",full)
    images={}
    for stage in ("advanced","repl","settled"):
        with Image.open(HERE/f"screen-{stage}.png") as fb, Image.open(HERE/f"root-{stage}.png") as root:
            pane=fb.convert("RGB").crop(PANE)
            assert ImageChops.difference(pane,root.convert("RGB").crop(PANE)).getbbox() is None
            images[stage]=dict(colors=len(pane.getcolors(pane.width*pane.height)),sha256=hashlib.sha256(pane.tobytes()).hexdigest())
    assert images["advanced"]["sha256"]!=images["settled"]["sha256"]
    assert images["repl"]==images["settled"]
    for phase in ("advanced","settled"):
        with Image.open(HERE/f"screen-{phase}.png") as img:
            rgb=img.convert("RGB")
            selected,other=((87,240),(87,300)) if phase=="advanced" else ((87,300),(87,240))
            assert rgb.getpixel(selected)==(147,192,31) and rgb.getpixel(other)==(0,0,0)
            if phase=="settled":
                rectangles=[(261,152,348,175),(354,152,441,175),(258,181,525,200)]
                assert [len(rgb.crop(box).getcolors(30000)) for box in rectangles]==[168,196,199]
    prev=(HERE/"windows-advanced.txt").read_text()
    tree=(HERE/"windows-settled.txt").read_text()
    assert "Warning Manager" in prev and "Script REPL" in prev
    assert "Script REPL" in tree and "Please click connect above" in tree and '"Connect"' in tree and '"Disconnect"' in tree
    packets=list(DECODER["release_messages"](gzip.decompress((HERE/"vehicle.tlog.gz").read_bytes())))
    hearts=[(ts,m) for ts,m in packets if (m.get_srcSystem(),m.get_srcComponent(),m.get_type())==(1,1,"HEARTBEAT")]
    assert hearts and all(not m.base_mode&128 for ts,m in hearts)
    after=[ts for ts,m in hearts if utc(clicks[-1][0])<=ts/1e6]
    assert len(after)>=50 and abs(hearts[-1][0]/1e6-utc(end))<=4
    cmd=Counter()
    ftp=Counter()
    outgoing=Counter()
    for _,m in packets:
        typ=m.get_type()
        assert typ not in {"SERIAL_CONTROL","PARAM_SET","PARAM_EXT_SET","SET_MODE"}
        if m.get_srcSystem()==255:
            outgoing[typ]+=1
            if typ=="FILE_TRANSFER_PROTOCOL":
                assert m.payload[3] in {1,2,4,5,15}
                ftp[m.payload[3]]+=1
        if typ in {"COMMAND_LONG","COMMAND_INT","COMMAND_ACK"}:
            assert m.command in {511,512,520,42428}
            cmd[f"{m.get_srcSystem()}/{m.get_srcComponent()} {typ} {m.command} {DECODER['MAV'].enums['MAV_CMD'][m.command].name}"]+=1
    assert set(outgoing)<=set("HEARTBEAT REQUEST_DATA_STREAM COMMAND_LONG TIMESYNC STATUSTEXT FILE_TRANSFER_PROTOCOL AUTOPILOT_VERSION_REQUEST PARAM_REQUEST_LIST PARAM_REQUEST_READ".split())
    result=dict(release_matched=1317,clicks=clicks,retained_before_termination=end,trace_lines=dict(advanced=adv,repl=repl,activate_enter=enter,activate_leave=leave),
        content_panes=images,wire_records=len(packets),disarmed_heartbeats=len(hearts),disarmed_from_repl_selection=len(after),
        outgoing_message_types=outgoing,command_requests_and_acks=cmd,ftp_opcodes=ftp)
    return json.loads(json.dumps(result))


def verify():
    result=collect()
    assert result==json.loads((HERE/"verification.json").read_text())
    return result


if __name__=="__main__":
    if sys.argv[1:]==["--record"]:
        (HERE/"verification.json").write_text(json.dumps(collect(),indent=2)+"\n")
    print(json.dumps(verify(),indent=2))
