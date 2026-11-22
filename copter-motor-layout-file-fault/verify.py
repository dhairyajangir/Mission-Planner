"""Verify the closed-stream fixture, packaged data, rendered rectangles and restored release."""
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile
from PIL import Image, ImageChops

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
PHASES=("baseline","missing","restored")


def image(stage):
    with Image.open(HERE/(stage+".png")) as img:
        return img.convert("RGB")


def verify():
    with ZipFile(ROOT/"mission-planner-portable.zip") as archive:
        inputs={name:archive.read(name) for name in ("MissionPlanner.exe","APMotorLayout.json")}
    hashes={name:hashlib.sha256(data).hexdigest() for name,data in inputs.items()}
    assert hashes==json.loads((HERE/"input-hashes.json").read_text())
    assert hashes["MissionPlanner.exe"]=="a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
    inventory=json.loads((HERE/"archive-comparison.json").read_text())
    assert inventory["matching"]==inventory["release_files"]==1317 and not inventory["missing"] and not inventory["changed"]
    assert inventory["archive_sha256"]=="ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    doc=json.loads(inputs["APMotorLayout.json"])
    assert doc["Version"]=="AP_Motors library test ver 1.2"
    layout,=[x for x in doc["layouts"] if x["Class"]==1 and x["Type"]==0]
    expected=["Motor Number: "+str(m["Number"])+", "+m["Rotation"] for m in sorted(layout["motors"],key=lambda m:m["TestOrder"])]
    assert len(expected)==4
    assert re.findall(r"^\s*(\w+):\s+\d+",(HERE/"interfaces.txt").read_text(),re.M)==["lo"]
    controls={}
    labels={}
    widgets={}
    for phase in PHASES:
        data=(HERE/(phase+".txt")).read_text(encoding="utf-8-sig").splitlines()
        assert data[:5]==["type=MissionPlanner.GCSViews.ConfigurationView.ConfigMotorTest","stream_open=False",
                           "vehicle_type=QUADROTOR","input=FRAME_CLASS:1,FRAME_TYPE:0","firmware=ArduCopter2"]
        assert data[5]=="layout_exists="+str(phase!="missing")
        file=(HERE/(phase+"-file.txt")).read_text().strip()
        assert file==("ABSENT" if phase=="missing" else hashes["APMotorLayout.json"]+"  APMotorLayout.json")
        rows=[r.split("\t") for r in data[6:]]
        assert all(len(r)==6 for r in rows)
        assert {"Class: Quad","Type: Plus"} <= {r[1] for r in rows if r[0]=="Label"}
        buttons=[r[1] for r in rows if r[0]=="MyButton" and re.fullmatch("Test motor [A-Z]",r[1])]
        assert buttons==["Test motor "+c for c in "ABCD"]
        widgets[phase]=[[r[1],r[2:]] for r in rows if r[0]=="MyButton"]
        motor=[r for r in rows if r[0]=="Label" and r[1].startswith("Motor Number:")]
        labels[phase]=[r[1] for r in motor]
        assert labels[phase]==([] if phase=="missing" else expected)
        tree=(HERE/(phase+"-tree.txt")).read_text()
        assert all('"'+button+'"' in tree for button in buttons)
        for t in expected: assert ('"'+t+'"' in tree)==(phase!="missing")
        controls[phase]=rows
    assert widgets["baseline"]==widgets["missing"]==widgets["restored"]
    assert controls["baseline"]==controls["restored"]
    healthy,fault,recovered=map(image,PHASES)
    assert ImageChops.difference(healthy,recovered).getbbox() is None
    regions=[]
    for row in controls["baseline"]:
        if row[1] not in expected:continue
        x,y,w,h=map(int,row[2:])
        box=(x,y,x+w,y+h)
        before=healthy.crop(box);after=fault.crop(box)
        assert len(before.getcolors(w*h))>10
        assert len(after.getcolors(w*h))==1
        assert ImageChops.difference(before,after).getbbox() is not None
        regions.append((row[1],box))
    assert len(regions)==4
    source=(ROOT/"mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigMotorTest.cs").read_text(encoding="utf-8-sig").splitlines()
    for n,token in {48:"get_motormax",61:"motor_layout.motors != null",169:'ContainsKey("FRAME_TYPE")',178:"MAV_TYPE.QUADROTOR",
                    180:"motormax = 4",240:"APMotorLayout.json",245:"AP_Motors library test ver 1.2",249:"layout.Class",258:"catch"}.items():
        assert token in source[n-1]
    return {"release_files_restored":1317,"button_count_each":4,"labels_by_phase":labels,"checked_rectangles":regions,
            "restored_framebuffer_matches_baseline":True}


if __name__=="__main__":
    print(json.dumps(verify(),indent=2))
