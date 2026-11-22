"""Re-read the release trace, control images, archive inventory and Copter telemetry."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy

from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PATTERN = re.compile(r"^\[(0x\w+):\s+([0-9.]+) \d+\] (ENTER|LEAVE): (\S+) ")


def collect():
    lines = (HERE / "release.log").read_text(errors="replace").splitlines()
    events = []
    for line, text in enumerate(lines):
        match = PATTERN.match(text)
        if match:
            thread, seconds, edge, method = match.groups()
            events.append((line, thread, seconds, edge, method, text))
    mandatory, = [i for i, line in enumerate(lines) if line.startswith("Open ") and "ConfigMandatory" in line]
    adsb, = [i for i, line in enumerate(lines) if line.startswith("Open ") and "ConfigADSB" in line]
    assert mandatory < adsb
    def matching(name, window):
        return [event for event in events if event[4].endswith(name) and window[0] < event[0] < window[1]]
    positive = matching("ConfigMandatory:Activate", (mandatory,adsb))
    assert [e[3] for e in positive] == ["ENTER","LEAVE"]
    target = matching("ConfigADSB:Activate", (adsb,len(lines)))
    bindings = matching("ConfigADSB:BindParamList", (adsb,len(lines)))
    assert [e[3] for e in target] == [e[3] for e in bindings] == ["ENTER","LEAVE"]
    switches = matching("BackstageView:ActivatePage", (adsb,len(lines)))
    assert [e[3] for e in switches] == ["LEAVE"]
    outer_start = matching("BackstageView:ActivatePage", (mandatory,adsb))[-1]
    assert outer_start[3] == "ENTER"
    selected = matching("BackstageViewButton:set_IsSelected", (target[1][0],switches[0][0]))
    assert [e[3] for e in selected] == ["ENTER","LEAVE"] and selected[0][5].endswith(", 1)")
    chain = [outer_start,target[0],*bindings,target[1],*selected,switches[0]]
    assert len({e[1] for e in chain+positive}) == 1 and [e[0] for e in chain] == sorted(e[0] for e in chain)
    def paint_count(bounds):
        return sum(event[3]=="ENTER" for event in matching("BackstageViewButton:OnPaint", bounds))
    assert paint_count((mandatory,adsb)) == 21 and paint_count((adsb,len(lines))) == 0
    ui_start, = [i for i,line in enumerate(lines) if line.startswith('"Base Thread"')]
    stop = next(i for i in range(ui_start+1,len(lines)) if not lines[i].strip())
    ui_dump = lines[ui_start:stop]
    assert len(ui_dump)==22 and all("at <unknown>" in frame for frame in ui_dump)
    observer = (HERE/"observation.log").read_text()
    assert "click ADSB" in observer and "click Mandatory after ADSB" in observer and "request Mono thread dump" in observer
    assert not any(s.startswith("Open ") for s in lines[adsb+1:])
    colors = {}
    for name in ("mandatory","adsb","after"):
        with Image.open(HERE / ("screen-"+name+".png")) as image:
            pane = image.convert("RGB").crop((260,152,1180,670))
            palette = pane.getcolors(476560)
            colors[name] = len(palette)
            if name != "mandatory":
                assert palette == [(476560,(38,39,40))]
    assert colors["mandatory"] == 198
    inventory = json.loads((HERE/"archive-comparison.json").read_text())
    assert inventory["matching"]==inventory["release_files"]==1317 and not inventory["changed"] and not inventory["missing"]
    assert inventory["archive_sha256"]=="ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    records = runpy.run_path(str(REPO / "gui-original-copter-adsb-display/verify.py"))["records"]
    packets = list(records(gzip.decompress((HERE / "vehicle.tlog.gz").read_bytes())))
    heartbeats = [body for _,sid,cid,kind,body in packets if (sid,cid,kind)==(1,1,0)]
    assert heartbeats and all(not b[6]&128 for b in heartbeats)
    assert not any(kind==246 or (sid==255 and kind==23) for _,sid,_,kind,body in packets)
    return {"release_files":1317,"ui_thread":chain[0][1],"transition":[[e[3],e[4],e[2],e[0]+1] for e in chain],
            "mandatory_menu_paint_count":21,"menu_paint_count_after_adsb_open":0,
            "unknown_ui_stack_frames":22,"pane_colors":colors,"disarmed_heartbeats":len(heartbeats),
            "decoded_records":len(packets),"param_writes":0,"adsb_vehicle":0,
            "release_log_sha256":hashlib.sha256((HERE/"release.log").read_bytes()).hexdigest()}


def verify():
    result = collect()
    assert result == json.loads((HERE/"verification.json").read_text())
    return result


if __name__=="__main__":
    import sys
    if sys.argv[1:] == ["--record"]:
        (HERE/"verification.json").write_text(json.dumps(collect(),indent=2)+"\n",encoding="utf8")
    print(json.dumps(verify(),indent=2))
