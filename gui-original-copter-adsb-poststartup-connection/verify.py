"""Check retained release provenance, X frames, debugger breadcrumbs and MAVLink records."""
from collections import Counter
from datetime import datetime
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import xml.etree.ElementTree as ET

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE_CAPTURE = ROOT / "gui-original-copter-osd/manual-verified"
REVISION = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"


def read_wire(folder):
    decoder = runpy.run_path(str(ROOT / "gui-original-copter-plan-download/verify.py"))
    records = list(decoder["release_messages"](gzip.decompress((folder / "vehicle.tlog.gz").read_bytes())))
    hearts = [m for _,m in records if (m.get_srcSystem(),m.get_srcComponent(),m.get_type()) == (1,1,"HEARTBEAT")]
    assert hearts and all((m.base_mode & 128) == 0 for m in hearts)
    out = [m for _,m in records if m.get_srcSystem() == 255]
    types = Counter(m.get_type() for m in out)
    assert set(types) <= {"HEARTBEAT","REQUEST_DATA_STREAM","COMMAND_LONG","TIMESYNC","STATUSTEXT",
                          "FILE_TRANSFER_PROTOCOL","AUTOPILOT_VERSION_REQUEST","PARAM_REQUEST_READ","PARAM_REQUEST_LIST"}
    commands = Counter(m.command for m in out if m.get_type() == "COMMAND_LONG")
    assert set(commands) <= {511,512,520,42428}
    ftp = Counter(m.payload[3] for m in out if m.get_type() == "FILE_TRANSFER_PROTOCOL")
    assert set(ftp) <= {1,2,4,5,15}
    return {"records":len(records),"disarmed_heartbeats":len(hearts),"outbound":dict(types),
            "command_long":{str(k):v for k,v in commands.items()},"ftp_opcodes":{str(k):v for k,v in ftp.items()}}


def parts_in_order(values,*wanted):
    indices = [values.index(x) for x in wanted]
    return indices == sorted(indices)


def sorting(path):
    text = path.read_text(errors="replace")
    pattern = r"^\[(0x[0-9a-f]+): (\d+\.\d+) \d+\] (ENTER|LEAVE): MissionPlanner\.GCSViews\.ConfigurationView\.ConfigADSB:(Activate|BindParamList) "
    edges = list(re.finditer(pattern,text,re.M))
    assert [(m[3],m[4]) for m in edges] == [("ENTER","Activate"),("ENTER","BindParamList"),("LEAVE","BindParamList"),("LEAVE","Activate")]
    assert len({m[1] for m in edges}) == 1
    markers = re.findall(r"^(Disposed|Sorted) (\d{2}\.\d{3})$",text[edges[1].end():edges[2].start()],re.M)
    assert [label for label,_ in markers] == ["Disposed","Sorted"]
    start,end = [stamp for _,stamp in markers]
    # The enclosing monotonic trace spans less than a minute; exactly one seconds-field rollover fits.
    bind = Decimal(edges[2][2]) - Decimal(edges[1][2])
    activate = Decimal(edges[3][2]) - Decimal(edges[0][2])
    interval = Decimal(end) - Decimal(start) + 60
    assert 0 < interval <= bind <= activate < 60 and Decimal(end) < Decimal(start)
    return {"disposed":start,"sorted":end,"sort_interval_s":str(interval),"bind_interval_s":str(bind),"activate_interval_s":str(activate)}


def read_stacks(folder):
    lines = (folder / "client.tsv").read_text().splitlines()
    stamps, events = zip(*(line.split("\t",1) for line in lines))
    assert list(stamps) == sorted(stamps)
    assert list(events[:6]) == ["connect begin","connect returned","vmstart get event begin",
                                "event VMStart","vmstart resume begin","vmstart resume returned"]
    phases = {}
    for i,event in enumerate(events):
        if not event.startswith("sample-ready "):
            continue
        name = event.split(" ",1)[1]
        stop = next((j for j in range(i+1,len(events)) if events[j].startswith("sample-ready ")),len(events))
        part = events[i:stop]
        assert (folder / ("request-" + name)).exists()
        frames = [e.split("\t")[-1] for e in part if e.startswith("frame\t")]
        done = next((e for e in part if e.startswith("complete " + name + " frames ")),None)
        if done:
            assert int(done.split()[-1]) == len(frames)
            assert "resume returned" in part and (folder / ("done-" + name)).is_file()
        thread_ids = [int(e.split()[-1]) for e in part if e.startswith("thread id ")]
        assert len(thread_ids) == 1 and "resume returned" in part
        assert f"getframes returned {len(frames)}" in part and parts_in_order(part, "suspend begin", "suspend returned", "getframes begin", "resume begin", "resume returned")
        begin = stamps[i+part.index("suspend begin")]
        after = stamps[i+part.index("resume returned")]
        elapsed = datetime.fromisoformat(after[:26]) - datetime.fromisoformat(begin[:26])
        phases[name] = {"suspend_begin_utc":begin,"resume_returned_utc":after,"thread_id":thread_ids[0],
                        "suspend_call_to_resume_return_ms":elapsed.total_seconds()*1000,"last_api_marker":part[-1] if not done else done,
                        "complete":bool(done),"named_ui": "thread name Base Thread" in part,"frames":frames}
    return phases


def measure(folder, confirmed):
    prepare = runpy.run_path(str(HERE / "run.py"))["prepare"]
    for name, content in zip(("capture.sh","Reader.cs"),prepare(confirmed)):
        assert (folder / name).read_text() == content
    profile = ET.parse(folder / "initial-user-config.xml").getroot()
    assert (profile.findtext("AutoConnect"), profile.findtext("comport")) == ("[]","TCP")
    ref = ET.parse(BASE_CAPTURE / "initial-user-config.xml").getroot()
    assert all(profile.findtext(k) == ref.findtext(k) for k in ("DisabledPlugins","AutoConnect","comport"))
    provenance = json.loads((folder / "archive-comparison.json").read_text())
    assert provenance["archive_sha256"] == REVISION and provenance["release_files"] == provenance["matching"] == 1317
    assert not provenance["missing"] and not provenance["changed"]
    observation = (folder / "observation.log").read_text()
    assert re.findall(r"^\s*(\w+):\s+\d+",observation.split("total 0",1)[0],re.M) == ["lo"]
    assert "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a  MissionPlanner.exe" in observation
    assert "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in observation
    release = (folder / "release.log").read_text(errors="replace")
    assert release.index("appload time") < release.index("TCP Open 127.0.0.1 5760") < release.index("Done 0 15968")
    assert "TotalReceived 1431 TotalReported 1431" in release and "Open MissionPlanner.GCSViews.InitialSetup" in release
    assert observation.index("observed appload time") < observation.index("observed ^remote host$") < observation.index("observed ^remote Port$")
    assert json.loads((folder / "guest-status.json").read_text())["exit"] == 0
    images = {}
    for shot in sorted(folder.glob("screen-*.png")):
        label = shot.stem.removeprefix("screen-")
        tree = (folder / ("windows-" + label + ".txt")).read_text()
        assert "Root window id" in tree
        with Image.open(shot) as canvas:
            rgb = canvas.convert("RGB")
        assert rgb.size == (1280,800)
        images[label] = hashlib.sha256(rgb.tobytes()).hexdigest()
    page_colors = {}
    if confirmed:
        for phase in ("mandatory","adsb-15","adsb-45","adsb-90"):
            with Image.open(folder / ("screen-"+phase+".png")) as photo:
                pane = photo.convert("RGB").crop((260,152,1180,670))
                colors = pane.getcolors(pane.width * pane.height)
            page_colors[phase] = len(colors)
            if phase != "mandatory":
                assert colors == [(476560,(38,39,40))]
                tree = (folder / ("windows-"+phase+".txt")).read_text()
                assert '"Flight Identification:"' in tree and '"Aircraft Registration"' in tree and '"Write Params"' in tree
        assert page_colors["mandatory"] == 198
    return {"pane_distinct_colors":page_colors,"outcome":(folder / "outcome.txt").read_text().strip(),"wire":read_wire(folder),
            "stacks":read_stacks(folder),"framebuffer_rgb_sha256":images}


def verify():
    actual = {name:measure(HERE if name == "first" else HERE/name,name != "first") for name in ("first","target-confirmed")}
    actual["sort_timings"] = {
        "with_debugger": sorting(HERE / "target-confirmed/release.log"),
        "ordinary": sorting(ROOT / "gui-original-copter-adsb-thread-samples/long-window/release.log"),
    }
    assert actual["sort_timings"]["with_debugger"]["sort_interval_s"] == "15.129"
    assert actual["sort_timings"]["ordinary"]["sort_interval_s"] == "11.932"
    stages = actual["target-confirmed"]["stacks"]
    assert list(stages) == ["mandatory","adsb-15","adsb-45","adsb-90"] and len({s["thread_id"] for s in stages.values()}) == 1
    assert all(s["complete"] and s["named_ui"] for s in stages.values())
    assert [len(s["frames"]) for s in stages.values()] == [40,23,37,41]
    assert "ConfigADSB::SortParamList" in "\n".join(stages["adsb-15"]["frames"])
    assert stages["adsb-15"]["frames"][0].endswith("ParameterMetaDataRepositoryAPM::GetParameterMetaData")
    assert all("MissionPlanner.GCSViews.FlightData::updateBindingSourceWork" in stages[k]["frames"] for k in ["mandatory","adsb-45","adsb-90"])
    assert actual == json.loads((HERE/"observed.json").read_text())
    return actual


if __name__ == "__main__":
    print(json.dumps(verify(),indent=2))
