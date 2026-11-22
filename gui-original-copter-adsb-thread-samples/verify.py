"""Verify phase samples, paired images, release trace, provenance and complete wire records."""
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

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PANE = (260, 152, 1180, 670)
TRACE = re.compile(r"^\[(0x\w+):\s+([\d.]+) \d+\] (ENTER|LEAVE): (\S+) ")


def collect():
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["matching"] == archive["release_files"] == 1317
    assert not archive["missing"] and not archive["changed"]
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    observation = (HERE / "observation.log").read_text()
    assert re.findall(r"^\s*(\w+):\s+\d+", observation, re.M) == ["lo"]
    assert "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in observation
    actions = (HERE / "actions.sh").read_text()
    assert (HERE / "capture.sh").read_text().endswith(actions)
    assert re.findall(r"^xdotool (.*click.*)$", actions, re.M) == [
        "mousemove 207 116 click 1", "mousemove 159 193 click 1", "mousemove 154 552 click 1"]
    identity = (HERE / "thread-identity.txt").read_text()
    assert len(set(re.findall(r"^(?:app_pid=|Pid:\s*|Tgid:\s*)(\d+)$", identity, re.M))) == 1
    assert "Name:\tBase Thread" in identity
    assert "Pid:\t30" in identity and "Tgid:\t30" in identity and "app_pid=30" in identity
    stages = {}
    prior = 0
    births = set()
    for stage in ("mandatory", "transition", "adsb"):
        with (HERE / f"samples-{stage}.tsv").open() as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        assert [int(r["sample"]) for r in rows] == list(range(32))
        births.update(r["start_ticks"] for r in rows)
        times = [float(r["uptime_s"]) for r in rows]
        assert prior < times[0] and all(b > a for a,b in zip(times,times[1:]))
        prior = times[-1]
        deltas = {}
        for name in ["runtime_ns","runqueue_ns","slices","utime_ticks","stime_ticks"]:
            values = [int(r[name]) for r in rows]
            assert values == sorted(values)
            deltas[name] = values[-1] - values[0]
        stages[stage] = dict(samples=len(rows), elapsed_s=round(times[-1] - times[0],3),
            states=dict(Counter(r["state"] for r in rows)), wchan=dict(Counter(r["wchan"] for r in rows)),
            cpu_percent=round(deltas["runtime_ns"] / 1e7 / (times[-1]-times[0]),2), **deltas)
    assert len(births) == 1
    panes = {}
    for stage in ("mandatory","adsb","late"):
        with Image.open(HERE / f"screen-{stage}.png") as raw, Image.open(HERE / f"root-{stage}.png") as xroot:
            a, b = [img.convert("RGB").crop(PANE) for img in (raw,xroot)]
        palette = a.getcolors(a.width*a.height)
        assert ImageChops.difference(a,b).getbbox() is None
        panes[stage] = dict(distinct_colors=len(palette), most_common=max(palette))
        if stage=="mandatory":
            assert len(palette)>100
        else:
            assert palette == [(476560,(38,39,40))]
            tree=(HERE / f"windows-{stage}.txt").read_text()
            assert "Flight Identification:" in tree and "Aircraft Registration" in tree
    events=[]
    lines=(HERE/"release.log").read_text(errors="replace").splitlines()
    pivot=next(i for i,s in enumerate(lines) if s.startswith("Open ") and "ConfigADSB ADSB" in s)
    positive=next(i for i,s in enumerate(lines) if s.startswith("Open ") and "ConfigMandatory" in s)
    for i,line in enumerate(lines):
        match=TRACE.match(line)
        if match:
            thread, seconds, edge, method=match.groups()
            events.append((i,thread,edge,method.split(".")[-1]))
    def edges(lo,hi,suffix):
        return [e for e in events if lo<e[0]<hi and e[3].endswith(suffix)]
    confirmed=[]
    for lo,hi,name in ((positive,pivot,"ConfigMandatory:Activate"),(pivot,len(lines),"ConfigADSB:Activate"),
                       (pivot,len(lines),"ConfigADSB:BindParamList")):
        pair=edges(lo,hi,name)
        assert [e[2] for e in pair]==["ENTER","LEAVE"]
        confirmed.extend(pair)
    assert len({e[1] for e in confirmed})==1
    paints=[len([e for e in edges(lo,hi,"BackstageViewButton:OnPaint") if e[2]=="ENTER"]) for lo,hi in ((positive,pivot),(pivot,len(lines)))]
    decoder=runpy.run_path(str(REPO/"gui-original-copter-plan-download/verify.py"))
    frames=list(decoder["release_messages"](gzip.decompress((HERE/"vehicle.tlog.gz").read_bytes())))
    hearts=[(ts,m) for ts,m in frames if (m.get_srcSystem(),m.get_srcComponent(),m.get_type())==(1,1,"HEARTBEAT")]
    assert hearts and all(not m.base_mode & 128 for ts,m in hearts)
    def stamp(label):
        match=re.search(r"^(\S+Z) "+label+"$",observation,re.M)
        return datetime.fromisoformat(match[1].replace("Z","+00:00")).timestamp()
    bounds=[stamp("begin Mandatory samples"),stamp("click ADSB"),stamp("end settled ADSB samples")]
    heartbeat_counts=[sum(start<=t/1e6<end for t,m in hearts) for start,end in zip(bounds,bounds[1:])]
    assert all(heartbeat_counts)
    outbound=[m for _,m in frames if m.get_srcSystem()==255]
    outbound_types=Counter(m.get_type() for m in outbound)
    assert set(outbound_types)<=set("HEARTBEAT REQUEST_DATA_STREAM COMMAND_LONG TIMESYNC STATUSTEXT FILE_TRANSFER_PROTOCOL AUTOPILOT_VERSION_REQUEST PARAM_REQUEST_READ PARAM_REQUEST_LIST".split())
    commands=Counter((m.command, decoder["MAV"].enums["MAV_CMD"][m.command].name) for m in outbound if m.get_type()=="COMMAND_LONG")
    assert {idx for idx,name in commands} <= {511,512,520,42428}
    assert not any(m.get_type() in {"ADSB_VEHICLE","PARAM_SET","PARAM_EXT_SET","SET_MODE"} for _,m in frames)
    ftp=Counter(m.payload[3] for m in outbound if m.get_type()=="FILE_TRANSFER_PROTOCOL")
    assert set(ftp)<={1,2,4,5,15}
    result=dict(release_matched=1317,leader_name=re.search(r"^Name:\s*(.+)",identity,re.M)[1],
                phase_samples=stages,content_panes=panes,menu_paints=paints,activate_binding_edges=[[i+1,t,e,m] for i,t,e,m in sorted(confirmed)],
                complete_wire_records=len(frames),disarmed_heartbeats=len(hearts),mandatory_and_postclick_heartbeats=heartbeat_counts,
                outbound_types=dict(outbound_types),outbound_commands={f"{idx} {name}":count for (idx,name),count in commands.items()},
                ftp_opcodes=dict(ftp))
    return json.loads(json.dumps(result))


def verify():
    result=collect()
    assert result == json.loads((HERE/"verification.json").read_text())
    return result


if __name__=="__main__":
    if sys.argv[1:]==["--record"]:
        (HERE/"verification.json").write_text(json.dumps(collect(),indent=2)+"\n")
    print(json.dumps(verify(),indent=2))
