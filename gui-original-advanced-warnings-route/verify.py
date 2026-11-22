"""Check the normal Advanced route using original screenshots, control bounds and archive identity."""
import hashlib
import json
from pathlib import Path
import re
import runpy

from PIL import Image

HERE = Path(__file__).resolve().parent
RUN = HERE/"recovered"
CAPTION = "Warning Manager"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def colors(image):
    return len(image.getcolors(image.width*image.height))


def collect():
    archive = json.loads((RUN/"archive-comparison.json").read_text())
    require(archive["matching"] == archive["release_files"] == 1317 and not archive["missing"] and not archive["changed"], "release members")
    require(archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9", "release archive")
    release = (RUN/"release.log").read_text(errors="replace")
    obs = (RUN/"observation.log").read_text()
    require(re.findall(r"^\s*(\w+):\s+\d+",obs,re.M)==["lo"], "guest network")
    require("Open MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced Advanced" in release, "active Advanced page")
    require([l.split(" click ")[1].split()[0] for l in obs.splitlines() if " click " in l]==["SETUP","Advanced","Warning"], "operator clicks")
    source = runpy.run_path(str(HERE.parent/"copter-warning-window-ownership/verify.py"))["verify"]()
    require(source["type"]=="MissionPlanner.Warnings.WarningsManager", "form ownership")
    tree = (RUN/"windows-advanced.txt").read_text()
    for label in (CAPTION,"MAVLink Inspector","FFT","Spectrogram"):
        require('"'+label+'"' in tree,"Advanced control")
    with Image.open(RUN/"screen-advanced.png") as im:
        pane_colors=colors(im.convert("RGB").crop((260,152,1180,670)))
    crops = {}
    digests = {}
    for stage in ("opened","settled"):
        m = re.search(r'^     (0x\w+) "Warning Manager": \(\)\s+(\d+)x(\d+)\+.*?\s+\+(\d+)\+(\d+)$',
                      (RUN/("windows-"+stage+".txt")).read_text(),re.M)
        require(m,stage+" top-level")
        handle,w,h,x,y=m.groups()
        w,h,x,y=map(int,(w,h,x,y))
        require("Map State: IsViewable" in (RUN/("manager-"+stage+".txt")).read_text(),stage+" visibility")
        subtree = (RUN/("windows-"+stage+".txt")).read_text().split(m.group(0),1)[1].split("\n     0x",1)[0]
        for control in ("Item type","Field","Comparison","Trigger","Color","Message","Repeat Interval","Save","+"):
            require('"'+control+'"' in subtree,stage+" dialog label "+control)
        counts={}
        pixel_digests={}
        for prefix in ("screen","framebuffer","client"):
            name=prefix+"-"+stage+".png"
            with Image.open(RUN/name) as im:
                rgb=im.convert("RGB")
                region=rgb if prefix=="client" else rgb.crop((x,y,x+w,y+h))
                require(region.size==(w,h),stage+" geometry")
                counts[prefix]=colors(region)
                pixel_digests[prefix]=hashlib.sha256(region.tobytes()).hexdigest()
            digests[name]=hashlib.sha256((RUN/name).read_bytes()).hexdigest()
        require(len(set(pixel_digests.values()))==1 and counts["client"]==345,stage+" readable client matches desktop")
        crops[stage]={"handle":handle,"width":w,"height":h,"x":x,"y":y,"color_counts":counts}
    for name in ("screen-advanced.png","windows-advanced.txt","windows-opened.txt","windows-settled.txt",
                 "release.log","observation.log"):
        digests[name]=hashlib.sha256((RUN/name).read_bytes()).hexdigest()
    return {"release_files":1317,"advanced_pane_colors":pane_colors,"manager":crops,"artifacts_sha256":digests}


def verify():
    result=collect()
    require(result==json.loads((HERE/"verification.json").read_text()), "retained observation")
    return result


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--record"]:
        (HERE/"verification.json").write_text(json.dumps(collect(),indent=2)+"\n",encoding="utf-8")
    print(json.dumps(verify(),indent=2))
