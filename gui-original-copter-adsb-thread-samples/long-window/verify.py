"""Verify the second guest's independent delay, thread, window and telemetry records."""
from collections import Counter
import csv
from datetime import datetime
import gzip
import json
from pathlib import Path
import re
import runpy
import sys
from PIL import Image, ImageChops

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
first=runpy.run_path(str(HERE.parent/"verify.py"))
DECODER=runpy.run_path(str(REPO/"gui-original-copter-plan-download/verify.py"))


def collect():
    assert json.loads((HERE/"profiler-inventory.json").read_text()) in (
        ["usr/bin/mono"], ["usr/bin/mono","usr/bin/mono-sgen"])
    inventory=json.loads((HERE/"archive-comparison.json").read_text())
    assert inventory["matching"]==inventory["release_files"]==1317 and not inventory["missing"] and not inventory["changed"]
    assert inventory["archive_sha256"]=="ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    obs=(HERE/"observation.log").read_text()
    assert re.findall(r"^\s*(\w+):\s+\d+",obs,re.M)==["lo"]
    assert "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in obs
    actions=(HERE/"actions.sh").read_text()
    assert (HERE/"capture.sh").read_text().endswith(actions)
    assert re.findall(r"^xdotool (.*click.*)$", actions, re.M)==[
        "mousemove 207 116 click 1","mousemove 159 193 click 1","mousemove 154 552 click 1"]
    click=re.search(r"^(\S+Z) click ADSB$",obs,re.M)[1]
    markers=re.findall(r"^(\S+Z) capture ADSB (\d+) seconds; elapsed=(\d+)$",obs,re.M)
    assert [int(mark) for _,mark,_ in markers]==[15,45,90]
    def sec(t):
        return datetime.fromisoformat(t.replace("Z","+00:00")).timestamp()
    for ts,mark,elapsed in markers:
        assert int(mark)<=int(elapsed)<=int(mark)+2 and abs(sec(ts)-sec(click)-int(elapsed))<=1
    identity=(HERE/"thread-identity.txt").read_text()
    assert "Name:\tBase Thread" in identity
    ids=re.findall(r"^(?:app_pid=|Pid:\s*|Tgid:\s*)(\d+)$",identity,re.M)
    assert len(ids)==3 and len(set(ids))==1
    stats={}
    starts=set()
    for phase in ("mandatory","transition","adsb-15","adsb-45","adsb-90"):
        with (HERE/f"samples-{phase}.tsv").open() as fh:
            rows=list(csv.DictReader(fh, delimiter="\t"))
        assert [int(r["sample"]) for r in rows]==list(range(32))
        starts.update(r["start_ticks"] for r in rows)
        a,b=rows[0],rows[-1]
        span=round(float(b["uptime_s"])-float(a["uptime_s"]),3)
        run=int(b["runtime_ns"])-int(a["runtime_ns"])
        assert 0<run<=int((span+.02)*1e9)
        stats[phase]=dict(seconds=span,runtime_ns=run,cpu_percent=round(run/1e7/span,2),
            states=dict(Counter(r["state"] for r in rows)),wait_channels=dict(Counter(r["wchan"] for r in rows)))
    assert len(starts)==1
    panes={}
    for phase in ("mandatory","adsb-15","adsb-45","adsb-90"):
        def pane(prefix):
            with Image.open(HERE/f"{prefix}-{phase}.png") as image:
                return image.convert("RGB").crop(first["PANE"])
        fb=pane("screen")
        assert ImageChops.difference(fb,pane("root")).getbbox() is None
        colors=fb.getcolors(fb.width*fb.height)
        panes[phase]=dict(colors=len(colors),most_common=max(colors))
        if phase=="mandatory":
            assert len(colors)>100
        else:
            tree=(HERE/f"windows-{phase}.txt").read_text()
            assert "Flight Identification:" in tree and "Aircraft Registration" in tree
    with Image.open(HERE/"screen-adsb-90.png") as screen:
        final=screen.convert("RGB")
    regions={"navigation":(86,539,256,568),"toolbar":(270,160,591,179),"hardware_description":(272,245,1000,284),
             "hardware_value":(272,290,480,312),"avoidance_value":(272,380,480,402)}
    pixels={key:len(final.crop(rect).getcolors(40000)) for key,rect in regions.items()}
    assert all(count>100 for count in pixels.values())
    assert final.getpixel((87,540))==(147,192,31)
    assert all(panes[p]["colors"]==1 for p in ("adsb-15","adsb-45"))
    assert panes["adsb-90"]["colors"]==980
    assert all(label in tree for label in ('"Write Params"','"Refresh Params"','"Find"','"Flight Identification:"',
                    '"Aircraft Registration"', 'Type of ADS-B hardware','Enable Avoidance using ADSB'))
    log=(HERE/"release.log").read_text(errors="replace").splitlines()
    mandatory=next(i for i,s in enumerate(log) if s.startswith("Open ") and "ConfigMandatory" in s)
    target=next(i for i,s in enumerate(log) if s.startswith("Open ") and "ConfigADSB" in s)
    paint=[]
    for lines in (log[mandatory:target], log[target:]):
        paint.append(sum("ENTER:" in x and "BackstageViewButton:OnPaint " in x for x in lines))
    pairs={}
    for suffix in ("ConfigADSB:Activate","ConfigADSB:BindParamList","BackstageView:ActivatePage"):
        edges=[(i+1,m[3]) for i,s in enumerate(log) if i>target and (m:=first["TRACE"].match(s)) and m[4].endswith(suffix)]
        assert [e for _,e in edges]==(["LEAVE"] if suffix.endswith("ActivatePage") else ["ENTER","LEAVE"])
        pairs[suffix]=edges
    first_paint=next((i,m) for i,s in enumerate(log) if i>target and (m:=first["TRACE"].match(s))
                     and m[3]=="ENTER" and m[4].endswith("BackstageViewButton:OnPaint"))
    def traced_time(line):
        return float(first["TRACE"].match(log[line-1])[2])
    paint_t=float(first_paint[1][2])
    timing=dict(first_menu_paint_line=first_paint[0]+1,
        seconds_since_adsb_activate_enter=round(paint_t-traced_time(pairs["ConfigADSB:Activate"][0][0]),5),
        seconds_since_switch_return=round(paint_t-traced_time(pairs["BackstageView:ActivatePage"][-1][0]),5))
    assert paint==[21,32]
    packets=list(DECODER["release_messages"](gzip.decompress((HERE/"vehicle.tlog.gz").read_bytes())))
    hearts=[ts for ts,m in packets if (m.get_srcSystem(),m.get_srcComponent(),m.get_type())==(1,1,"HEARTBEAT")]
    assert hearts and all(not m.base_mode&128 for ts,m in packets if m.get_type()=="HEARTBEAT" and m.get_srcSystem()==1)
    times=[sec(click)]+[sec(ts) for ts,_,_ in markers]
    intervals=[sum(a<=t/1e6<b for t in hearts) for a,b in zip(times,times[1:])]
    assert all(intervals) and hearts[-1]/1e6>=times[-1]
    outgoing=Counter(m.get_type() for _,m in packets if m.get_srcSystem()==255)
    assert set(outgoing)<=set("HEARTBEAT REQUEST_DATA_STREAM COMMAND_LONG TIMESYNC STATUSTEXT FILE_TRANSFER_PROTOCOL AUTOPILOT_VERSION_REQUEST PARAM_REQUEST_LIST PARAM_REQUEST_READ".split())
    cmds=Counter()
    ftp=Counter()
    for _,m in packets:
        kind=m.get_type()
        assert kind not in {"ADSB_VEHICLE","PARAM_SET","PARAM_EXT_SET","SET_MODE"}
        if kind in {"COMMAND_INT","COMMAND_LONG","COMMAND_ACK"}:
            assert m.command in {511,512,520,42428}
            name=DECODER["MAV"].enums["MAV_CMD"][m.command].name
            cmds[f"{m.get_srcSystem()}/{m.get_srcComponent()} {kind} {m.command} {name}"]+=1
        if kind=="FILE_TRANSFER_PROTOCOL" and m.get_srcSystem()==255:
            assert m.payload[3] in {1,2,4,5,15}
            ftp[m.payload[3]]+=1
    result=dict(archive_matches=1317,main_thread_pid=ids[0],capture_markers=markers,thread=stats,panes=panes,
        menu_onpaint_entries=paint,paint_timing=timing,visible_regions=pixels,trace_edges=pairs,decoded_records=len(packets),disarmed_heartbeats=len(hearts),
        interval_heartbeats=intervals,outgoing_types=outgoing,command_messages_and_acks=cmds,ftp_opcodes=ftp)
    return json.loads(json.dumps(result))


def verify():
    result=collect()
    assert result==json.loads((HERE/"verification.json").read_text())
    return result


if __name__=="__main__":
    if sys.argv[1:]==["--record"]:
        (HERE/"verification.json").write_text(json.dumps(collect(),indent=2)+"\n")
    print(json.dumps(verify(),indent=2))
