"""Check the five uncovered measurements against raw X data and the saved stock release trace."""
import csv
from datetime import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import runpy
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PREVIOUS = ROOT / "gui-original-copter-adsb-thread-samples/long-window"
PANE = (260,152,1180,670)
PHASES = ["untouched-start","before","after","after-12","after-42"]


def rgb(path):
    with Image.open(path) as source:
        return source.convert("RGB")


def pixel_stats(im):
    return {"colors":len(im.getcolors(im.width*im.height)), "rgb_sha256":hashlib.sha256(im.tobytes()).hexdigest()}


def geometry(path):
    text = path.read_text()
    window, = re.findall(r"Window id: (0x[0-9a-f]+)",text)
    vals = [int(re.search(label+r":\s*(-?\d+)",text)[1]) for label in ["Absolute upper-left X","Absolute upper-left Y","Width","Height"]]
    assert "Map State: IsViewable" in text
    return window, vals


def seconds(text):
    return datetime.fromisoformat(text[:26])


def measure():
    destination = HERE/"comparison"
    expected_source = runpy.run_path(str(HERE/"run.py"))["prepare"](True)
    assert (destination/"capture.sh").read_text() == expected_source and "debugger-agent" not in expected_source
    assert "mono --interp --debug --trace=" in expected_source
    rel = json.loads((destination/"archive-comparison.json").read_text())
    assert rel["matching"] == rel["release_files"] == 1317 and not rel["missing"] and not rel["changed"]
    assert rel["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    profile = ET.parse(destination/"initial-user-config.xml").getroot()
    assert profile.findtext("AutoConnect") == "[]" and profile.findtext("comport") == "TCP"
    assert json.loads((destination/"guest-status.json").read_text())["exit"] == 0
    assert (destination/"outcome.txt").read_text().strip().endswith("matched expose observation complete")
    obs = (destination/"observation.log").read_text()
    assert re.findall(r"^\s*(\w+):\s+\d+",obs.split("total 0",1)[0],re.M) == ["lo"]
    assert "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in obs
    release = (destination/"release.log").read_text(errors="replace")
    assert release.index("appload time") < release.index("TCP Open 127.0.0.1 5760") < release.index("Done 0 15968")
    assert "TotalReceived 1431 TotalReported 1431" in release
    edges = list(re.finditer(r"^\[(0x[0-9a-f]+): (\d+\.\d+) \d+\] (ENTER|LEAVE): MissionPlanner\.GCSViews\.ConfigurationView\.ConfigADSB:(Activate|BindParamList) ",release,re.M))
    assert [(m[3],m[4]) for m in edges] == [("ENTER","Activate"),("ENTER","BindParamList"),("LEAVE","BindParamList"),("LEAVE","Activate")]
    markers = re.findall(r"^(Disposed|Sorted) (\d{2}\.\d{3})$",release[edges[1].end():edges[2].start()],re.M)
    assert [m[0] for m in markers] == ["Disposed","Sorted"]
    interval = Decimal(markers[1][1])-Decimal(markers[0][1])
    if interval < 0:
        interval += 60
    assert Decimal(0) < interval < Decimal(edges[2][2])-Decimal(edges[1][2]) < Decimal(60)
    cover, area = geometry(destination/"geometry-cover.txt")
    assert cover in (destination/"windows-covered.txt").read_text() and area[0] <= PANE[0] and area[1] <= PANE[1]
    assert area[0]+area[2] >= PANE[2] and area[1]+area[3] >= PANE[3]
    with (destination/"covered-pixels.tsv").open() as stream:
        covered = list(csv.DictReader(stream,delimiter="\t"))
    assert [(row["x"],row["y"]) for row in covered] == [("100","110"),("350","180"),("700","260"),("1140","620"),("1230","720")]
    assert all(row["rgb"] == "52b99a" for row in covered)
    times = dict(re.findall(r"^(\S+Z) begin uncovered (\S+)$",obs,re.M))
    by_phase = {phase:time for time,phase in times.items()}
    assert list(by_phase)==PHASES
    cover_up, = re.findall(r"^(\S+Z) cover visible ",obs,re.M)
    cover_down, = re.findall(r"^(\S+Z) dismissing only local cover ",obs,re.M)
    assert obs.index("completed activation before matched observations") < obs.index("begin uncovered untouched-start")
    assert by_phase["before"] < cover_up < cover_down < by_phase["after"]
    assert (seconds(by_phase["before"])-seconds(by_phase["untouched-start"])).total_seconds() >= 12
    assert (seconds(by_phase["after-12"])-seconds(by_phase["after"])).total_seconds() >= 12
    previous = {phase:pixel_stats(rgb(PREVIOUS/("screen-adsb-"+phase+".png")).crop(PANE)) for phase in ("15","45","90")}
    assert [previous[k]["colors"] for k in ("15","45","90")] == [1,1,980]
    measurements = {}
    corners = []
    for phase in PHASES:
        physical = rgb(destination/("screen-"+phase+".png"))
        root = rgb(destination/("root-"+phase+".png"))
        physical_pane = physical.crop(PANE)
        tree = (destination/("windows-"+phase+".txt")).read_text()
        assert "Foreground expose control" not in tree and "Aircraft Registration" in tree and "Flight Identification:" in tree
        assert physical.size == root.size == (1280,800)
        child_windows = {}
        for key in ("id","registration"):
            xid, bounds = geometry(destination/("geometry-"+key+"-"+phase+".txt"))
            child = rgb(destination/("client-"+key+"-"+phase+".png"))
            x,y,w,h = bounds
            assert child.size == (w,h)
            child_windows[key] = {"xid":xid,"bounds":bounds,"direct":pixel_stats(child),
                                  "framebuffer_region":pixel_stats(physical.crop((x,y,x+w,y+h)))}
        measurements[phase] = {"utc":by_phase[phase],"pane":pixel_stats(physical_pane),"root_pane":pixel_stats(root.crop(PANE)),
                               "root_agrees":ImageChops.difference(physical_pane,root.crop(PANE)).getbbox() is None,"clients":child_windows}
        corners.append([row["rgb"] != "%02x%02x%02x"%physical.getpixel((int(row["x"]),int(row["y"]))) for row in covered])
    assert all(corners[1]) and all(corners[2])
    assert all(row["root_agrees"] for row in measurements.values())
    assert measurements["untouched-start"]["pane"] == previous["15"] == previous["45"]
    assert all(measurements[phase]["pane"] == previous["90"] for phase in PHASES[1:])
    assert area == [0,0,1278,798]
    assert len({row["clients"]["id"]["direct"]["rgb_sha256"] for row in measurements.values()})==1
    assert len({row["clients"]["registration"]["direct"]["rgb_sha256"] for row in measurements.values()})==1
    assert all(len({entry["clients"][name]["xid"] for entry in measurements.values()}) == 1 for name in ("id","registration"))
    wire = runpy.run_path(str(ROOT/"gui-original-copter-adsb-poststartup-connection/verify.py"))["read_wire"](destination)
    pilot_release = json.loads((HERE/"archive-comparison.json").read_text())
    assert pilot_release["matching"] == 1317 and not pilot_release["changed"] and not pilot_release["missing"]
    assert (HERE/"capture.sh").read_text() == runpy.run_path(str(HERE/"run.py"))["prepare"]()
    assert json.loads((HERE/"guest-status.json").read_text())["exit"] == 127
    pilot_observer = (HERE/"observation.log").read_text()
    assert "python3: command not found" in pilot_observer and "cover visible" in pilot_observer
    assert not (HERE/"screen-after.png").exists()
    pilot = {}
    for phase in ("untouched-start","before"):
        pane=rgb(HERE/("screen-"+phase+".png")).crop(PANE)
        assert ImageChops.difference(pane,rgb(HERE/("root-"+phase+".png")).crop(PANE)).getbbox() is None
        pilot[phase]=pixel_stats(pane)
    assert [p["colors"] for p in pilot.values()] == [1,980]
    return {"pilot_uncovered":pilot,"release_files":rel["matching"],"sort_interval_s":str(interval),"cover_area":area,"cover_up_utc":cover_up,
            "cover_dismiss_utc":cover_down,"covered_pixels":covered,"phases":measurements,"ordinary_prior":previous,"wire":wire}


def verify():
    result = measure()
    assert result == json.loads((HERE/"observed.json").read_text())
    return result


if __name__=="__main__":
    print(json.dumps(verify(),indent=2))
