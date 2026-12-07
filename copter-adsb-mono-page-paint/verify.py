"""Verify the retained guest framebuffer, measured paint events and release identity."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from PIL import Image

HERE=Path(__file__).resolve().parent
REFERENCE=HERE.parent/"copter-adsb-native-page-paint/replay.py"
spec=importlib.util.spec_from_file_location("native_comparator",REFERENCE)
native=importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

def observe():
    data=native.summarize(HERE)
    data["mono_version"]=(HERE/"mono-version.txt").read_text().splitlines()[0]
    assert "6.8.0.105" in data["mono_version"]
    interfaces=(HERE/"interfaces.txt").read_text().splitlines()[2:]
    assert len(interfaces)==1 and interfaces[0].strip().startswith("lo:")
    for name,stage in data["stages"].items():
        origin=list(map(int,(HERE/(name+"-origin.txt")).read_text().split()))
        stage["screen_origin"]=origin
        x,y=origin
        with Image.open(HERE/(name+"-screen.png")) as im:
            image=im.convert("RGB")
            assert image.size==(1280,800)
            stage["screen_rgb_sha256"]=hashlib.sha256(image.tobytes()).hexdigest()
            page=image.crop((x,y,x+stage["width"],y+stage["height"]))
            stage["screen_colors"]=len(page.getcolors(page.width*page.height))
            for c in stage["controls"]:
                l,t,w,h=c["xywh"]
                if l<0 or t<0 or w<=0 or h<=0 or l+w>page.width or t+h>page.height: continue
                crop=page.crop((l,t,l+w,t+h))
                colors=crop.getcolors(w*h)
                c["screen_colors"]=len(colors)
                if len(colors)==1: c["screen_rgb"]=list(colors[0][1])
        assert stage["posted"]==1 and stage["ticks"]==5 and stage["writes"]==0
        assert stage["wm_paint"]>0 and stage["paint_callbacks"]>0
        assert stage["requested_colors"]==1 and stage["screen_colors"]>100
        style=[]
        for line in (HERE/(name+"-label-style.tsv")).read_text(encoding="utf-8-sig").splitlines():
            label,caption,fore,back,font,size,align=line.split("\t")
            style.append(dict(name=label,text=caption,foreground=fore,background=back,font=font,points=size,align=align))
        stage["label_style"]=style
    assert data["runtime"]["architecture"]=="x64"
    assert data["stages"]["mandatory"]["controls"][1]["screen_colors"]>20
    labels=data["stages"]["adsb"]["controls"]
    for text in ("ADSB Type (ADSB_TYPE)","Enable Avoidance using ADSB (AVD_ENABLE)"):
        c,=[v for v in labels if v["caption"]==text]
        assert c["visible"] and c["wm_paint"]>0 and c["paint_callbacks"]>0
        assert c["screen_rgb"]==[38,39,40] and c["xywh"][2:]==[800,16]
    for caption in ("Flight Identification:","Aircraft Registration","Disabled","Description:"):
        cases=[v for v in labels if v["caption"].startswith(caption)]
        assert cases and all(v["screen_colors"]>20 for v in cases)
    assert data["release_files"]==json.loads((REFERENCE.parent/"observations.json").read_text())["release_files"]
    return data

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    result=observe()
    frozen=HERE/"observations.json"
    if args.record: frozen.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    assert result==json.loads(frozen.read_text())
    print("Verified Mono paint events, liveness, release identity and direct vs requested pixels.")
