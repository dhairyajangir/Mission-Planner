"""Verify the archived text assignments and compare the same two framebuffer crops in every phase."""
import csv
import hashlib
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KEYS = ("ADSB_TYPE", "AVD_ENABLE")
PHASES = ("original","repaint","h17","h18","h20","h24","restore","smaller","font-restore")
BG = (38,39,40)


def read_png(path):
    with Image.open(path) as im:
        return im.convert("RGB")


def count(crop):
    colors = crop.getcolors(crop.width * crop.height)
    return sum(n for n,color in colors if color != BG)


def verify(folder):
    if not __debug__:
        raise RuntimeError("Use Python with assertions enabled")
    prior = ROOT/"copter-adsb-mono-page-paint"
    original = ROOT/"gui-original-copter-adsb-thread-samples/long-window"
    release = ROOT/"mission-planner-portable"
    manifest = json.loads((prior/"observations.json").read_bytes())["release_files"]
    for name,digest in manifest.items():
        assert hashlib.sha256((release/name).read_bytes()).hexdigest() == digest, name
    vehicle = ET.parse(release/"ParameterMetaDataBackup.xml").getroot().find("ArduCopter2")
    captions = {k:vehicle.findtext(k+"/DisplayName")+" ("+k+")" for k in KEYS}
    descriptions = {k:vehicle.findtext(k+"/Description") for k in KEYS}
    assert list(captions.values()) == ["ADSB Type (ADSB_TYPE)", "Enable Avoidance using ADSB (AVD_ENABLE)"]
    mono = (folder/"mono-version.txt").read_text()
    assert "6.8.0.105" in mono
    assert [r.strip().split(":")[0] for r in (folder/"interfaces.txt").read_text().splitlines()[2:]] == ["lo"]
    with (folder/"facts.tsv").open(encoding="utf-8-sig",newline="") as f:
        records = list(csv.reader(f,delimiter="\t"))
    assert records[0][0:2] == ["runtime","x64"]
    assert [r[1] for r in records[1::4]] == list(PHASES) and len(records)==1+4*len(PHASES)
    before = read_png(folder/"original.png")
    assert before.size == (1280,800)
    assert not ImageChops.difference(before,read_png(prior/"adsb-screen.png")).getbbox()
    for phase in PHASES:
        screen = read_png(folder/(phase+".png"))
        mask = Image.new("L",before.size,0)
        observed = []
        for key in KEYS:
            labels = {r[3]:r for r in records if r[0]=="sample" and r[1:3]==[phase,key]}
            assert set(labels)=={"myLabel1","label1"}
            h,d = labels["myLabel1"],labels["label1"]
            assert h[4]==captions[key] and " ".join(d[4].split()) == "Description: "+" ".join(descriptions[key].split())
            assert h[14:20] == d[14:20] == ["FFFFFFFF","FF262728","True","True","True","0"]
            x,y,w,height = map(int,h[5:9])
            assert (x,y,w)==(238,102 if key==KEYS[0] else 191,800)
            assert height == (int(phase[1:]) if phase.startswith("h") else 16)
            assert h[9:14] == (["DejaVu Sans","8.25","Bold","13","17"] if phase=="smaller" else ["DejaVu Sans","9.75","Bold","16","20"])
            box = (x,y,x+w,y+16)
            mask.paste(255,box)
            observed.append(count(screen.crop(box)))
        remaining = ImageChops.difference(screen,before)
        remaining.paste((0,0,0),(0,0,*before.size),mask)
        assert not remaining.getbbox(), phase
        expected = [1155,2078] if phase.startswith("h") else ([887,1644] if phase=="smaller" else [0,0])
        assert observed==expected, (phase,observed)
    # Different measurements: the integrated Mono X framebuffer and native Windows DrawToBitmap.
    tree = (original/"windows-adsb-90.txt").read_text()
    stock = read_png(original/"screen-adsb-90.png")
    native = ROOT/"copter-adsb-native-page-paint"
    requested = read_png(native/"adsb-requested.png")
    for key,y,win_y,n in zip(KEYS,(229,318),(80,169),(1078,1973)):
        assert f'"{captions[key]}": ()  829x16+4+3  +274+{y}' in tree
        assert count(stock.crop((274,y,1103,y+16))) == 0
        assert count(requested.crop((16,win_y,832,win_y+16))) == n
    print("Both stock captions present. Mono heading pixels 0/0 at 16, 1155/2078 at 17, 0/0 after restoration.")


if __name__=="__main__":
    verify(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else HERE/"observed")
