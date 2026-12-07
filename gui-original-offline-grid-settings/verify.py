"""Check the retained release GUI capture without opening the application."""
from pathlib import Path
from itertools import groupby
import hashlib
import json
import re
from zipfile import ZipFile
from PIL import Image

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def verify():
    archive=json.loads((HERE/"archive-comparison.json").read_text())
    assert archive["matching"]==archive["release_files"]==1317 and not archive["missing"] and not archive["changed"]
    assert len(archive["added"])==2 and all(n.endswith("MissionPlanner.log") for n in archive["added"])
    assert archive["archive_sha256"]=="ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    instructions=(HERE/"registration.txt").read_text()
    with ZipFile(ROOT/"mission-planner-portable.zip") as package:
        assert hashlib.sha256(package.read("MissionPlanner.exe")).hexdigest() in instructions
    for sig in ("::surveyGridToolStripMenuItem_Click","MissionPlanner.Grid.GridPlugin::.ctor",
                "MissionPlanner.Plugin.PluginHost::.ctor","MissionPlanner.Grid.GridPlugin::but_Click",
                "MissionPlanner.Grid.GridUI::.ctor","get_FPDrawnPolygon","::ShowDialog()"):
        assert sig in instructions,sig
    log=(HERE/"release.log").read_text(encoding="utf8",errors="replace")
    for msg in ("Plugin Init Grid","Plugin MissionPlanner.Gridv2.dll is disabled","Plugin MissionPlanner.SimpleGrid.dll is disabled",
                "Open MissionPlanner.GCSViews.FlightPlanner FlightPlanner"):
        assert msg in log,msg
    capture=(HERE/"capture.sh").read_text()
    assert "cp /tmp/fb/Xvfb_screen0" in capture and "mono --interp MissionPlanner.exe" in capture
    obs=(HERE/"observation.log").read_text()
    network=obs.split("total 0",1)[0].splitlines()
    assert sum(bool(re.match(r"\s*\w+:",line)) for line in network)==1 and any("lo:" in l for l in network)
    points=[tuple(map(float,r.split())) for r in (HERE/"example.poly").read_text().splitlines()]
    assert len(points)==len(set(points))==4
    assert len({p[0] for p in points})==len({p[1] for p in points})==2
    acts=(HERE/"actions.tsv").read_text().splitlines()
    assert acts[0]=="left 159 118 plan" and "path 0 0 polygon-file" in acts
    at=acts.index("left 722 633 survey-open")
    assert all(a.startswith(("hover ","finish ")) for a in acts[at+1:])
    tree=(HERE/"windows-preview.txt").read_text()
    assert re.search(r'"Survey \(Grid\)": \(\)\s+1008x645\+22\+22',tree)
    for label in ("Simple Options","Boundary","Advanced Options","Accept","No of Strips:","36992 m^2","3"):
        assert '"'+label+'"' in tree
    with Image.open(HERE/"screen-preview.png") as frame:
        assert frame.size==(1280,800)
        img=frame.convert("RGB")
        def bands(color):
            ys=[y for y in range(99,480) if all(img.getpixel((x,y))==color for x in range(205,545))]
            groups=[]
            for _,consecutive in groupby(enumerate(ys),lambda z:z[1]-z[0]):
                rows=[y for _,y in consecutive]
                groups.append([rows[0],rows[-1]])
            return groups
        strips = bands((255,255,0))
        assert strips == [[236,239],[320,323],[405,408]]
        assert bands((255,0,0))==[[163,164],[443,444]]
    return {"vertices": len(points), "observed_strips": len(strips), "release_members": archive["matching"]}

if __name__=="__main__":
    print(verify())
