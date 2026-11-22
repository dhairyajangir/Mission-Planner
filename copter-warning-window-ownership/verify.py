"""Match the captured Warning Manager to its release handler, window tree and pixels."""
import argparse
import json
from pathlib import Path
import re
import runpy
from xml.etree import ElementTree

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GUI = ROOT / "gui-original-warnings-help"
SRC = ROOT / "mission-planner-1.3.83-source"
FORM = "MissionPlanner.Warnings.WarningsManager"
TITLE = "Warning Manager"
WINDOW = re.compile(r'^\s*(0x[0-9a-f]+) "Warning Manager": \(\)\s+(\d+)x(\d+)\+(\d+)\+(\d+)', re.M)


def require(value, message):
    if not value:
        raise ValueError(message)


def verify():
    original = runpy.run_path(str(GUI/"verify.py"))["verify"]()
    il = (HERE/"registration.txt").read_text()
    require("Owner "+FORM+" : System.Windows.Forms.Form" in il, "wrong owner")
    ctor = "newobj System.Void "+FORM+"::.ctor()"
    for route, button, handler, resx in (
        ("MissionPlanner.temp", "button3", "button3_Click", SRC/"temp.resx"),
        ("MissionPlanner.GCSViews.ConfigurationView.ConfigAdvanced", "but_warningmanager", "but_warningmanager_Click",
         SRC/"GCSViews/ConfigurationView/ConfigAdvanced.resx")):
        require(ElementTree.parse(resx).findtext(f".//data[@name='{button}.Text']/value") == TITLE, "button text")
        code = il.split(route+"::InitializeComponent()",1)[1]
        require(route+"::"+button+"\n" in code.split("::add_Click(",1)[0], "button wiring")
        require("ldftn System.Void "+route+"::"+handler+"(" in code.split("::add_Click(",1)[0], "click target")
        body = code.split("\nSystem.Void "+route+"::"+handler+"(",1)[1].split(": ret",1)[0]
        require(ctor in body and "System.Windows.Forms.Control::Show()" in body, "window creation")
    before = WINDOW.findall((GUI/"tools-ready.txt").read_text())
    require(len(before)==1 and before[0][1:3]==("125","13"), "tools button")
    crops = {}
    for label, size in (("manager-open",(872,238)),("manager-repaint",(890,260))):
        found = WINDOW.findall((GUI/(label+".txt")).read_text())
        require(len(found)==2 and before[0] in found, "separate window")
        window, = [entry for entry in found if entry[0] != before[0][0]]
        handle, width, height, x, y = window
        width,height,x,y = map(int, (width,height,x,y))
        require((width,height)==size and (x,y)==(44,44), "wrong dialog bounds")
        require((GUI/"manager-tree.txt").read_text().splitlines()[0].strip().startswith(handle+" "), "dialog control owner")
        with Image.open(GUI/(label+".png")) as image:
            region = image.convert("RGB").crop((x,y,x+width,y+height))
            require(region.getcolors(width*height)==[(width*height,(0,0,0))], "dialog pixels")
        crops[label] = {"handle":handle,"size":[width,height],"black_pixels":width*height}
    return {"type":FORM,"observed_route":"MissionPlanner.temp::button3_Click","alternate_route_exercised":False,
            "release_files":original["original_release_files"],"named_controls":original["named_dialog_controls"],
            "screens":crops,"rule_edited_or_saved":False}


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--replay-il",action="store_true",help="Read the pinned release using Windows .NET Framework")
    args=parser.parse_args()
    if args.replay_il:
        inspect=runpy.run_path(str(HERE/"read_registration.py"))["inspect"]
        require(inspect().splitlines()==(HERE/"registration.txt").read_text().splitlines(), "release IL replay")
    print(json.dumps(verify(),indent=2))
