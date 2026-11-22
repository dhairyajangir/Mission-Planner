"""Observe an isolated stock display with one passive framebuffer reader on the host."""
from pathlib import Path
import csv
import gzip
import hashlib
import json
import runpy
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
EXPOSE=ROOT/"gui-original-copter-adsb-expose-comparison"
WORK=Path("/tmp/mission-planner-original-gui-nov21")
REFERENCE="29424a102ffd9395e0a2930a27d6bee4ff583907026009f1333182fc949b59aa"
BLANK="d15576b3015223f7ca3330b9c05cb4441d6dfa0f64091b7137d8bebbe214810f"


def script():
    text=runpy.run_path(str(EXPOSE/"run.py"))["prepare"](True).split("observe_pane() {",1)[0]
    text=text.replace("mkdir -p /tmp/framebuffer","mkdir -p /evidence/fb; ln -s /evidence/fb /tmp/framebuffer")
    before=" MissionPlanner.exe >/evidence/release.log"
    extra=",M:MissionPlanner.GCSViews.FlightData:updateBindingSourceWork,M:MissionPlanner.GCSViews.ConfigurationView.ConfigADSB:SortParamList,M:MissionPlanner.Controls.ValuesControl:OnPaint"
    assert text.count(before)==1
    text=text.replace(before,extra+before)
    mark="click_control '^[[:space:]]+ADSB$' adsb"
    assert text.count(mark)==1
    text=text.replace(mark,"touch /evidence/watch\nfor n in {1..60}; do [[ -e /evidence/observing ]] && break; sleep 0.1; done\n[[ -e /evidence/observing ]]\n"+mark)
    return text+"""for n in {1..110}; do [[ -e /evidence/seen ]] && break; sleep 1; done
snapshot final
finish 'passive display sampling ended'
"""


def digest(raw):
    head=struct.unpack(">25I",raw[:100])
    assert (head[1],head[4],head[5],head[7],head[11],head[12])==(7,1280,800,0,32,5120)
    start=head[0]+head[19]*12
    pane=b"".join(raw[start+y*5120+260*4:start+y*5120+1180*4] for y in range(152,670))
    rgb=bytearray(920*518*3)
    rgb[0::3],rgb[1::3],rgb[2::3]=pane[2::4],pane[1::4],pane[0::4]
    return hashlib.sha256(rgb).hexdigest()


def sample(guest,job,target):
    end=time.monotonic()+360
    while not (guest/"watch").is_file() and job.poll() is None and time.monotonic()<end:
        time.sleep(.2)
    if not (guest/"watch").is_file(): return
    stable=0
    names=set()
    seen_blank=False
    with (target/"samples.csv").open("x",newline="") as output:
        log=csv.writer(output); log.writerow(("utc_start_ns","utc_end_ns","pane_sha256","retained"))
        while job.poll() is None and time.monotonic()<end:
            t=time.monotonic(); a=time.time_ns()
            try: data=(guest/"fb/Xvfb_screen0").read_bytes()
            except FileNotFoundError:
                if (guest/"outcome.txt").exists(): break
                raise
            b=time.time_ns()
            if len(data)<1280*800*4 and (guest/"outcome.txt").exists(): break
            value=digest(data); name=""
            if not names: name="preclick"
            elif value==BLANK:
                name="blank";seen_blank=True
            elif value==REFERENCE: name="reference"
            elif seen_blank: name="intermediate"
            if name in names: name=""
            if name:
                (guest/("sample-"+name+".xwd")).write_bytes(data);names.add(name)
            log.writerow((a,b,value,name));output.flush()
            (guest/"observing").touch()
            stable=stable+1 if value==REFERENCE else 0
            if stable==15:
                (guest/"seen").touch()
                break
            time.sleep(max(0,.1-(time.monotonic()-t)))


def run(target):
    target.mkdir(exist_ok=False,parents=True)
    launcher=ROOT/"research-tools/observe-original-copter-sensors.sh"
    template=launcher.read_text()
    hook='cp "$evidence/capture.sh" "$out/capture.sh"'
    assert template.count(hook)==1
    with tempfile.TemporaryDirectory(prefix="adsb-pane-",dir=WORK) as temp:
        stage=Path(temp); (stage/"capture.sh").write_text(script())
        replacement=f'cp {shlex.quote(str(stage/"capture.sh"))} "$out/capture.sh"\nprintf "%s" "$out" > {shlex.quote(str(stage/"path"))}'
        job=subprocess.Popen(["bash","-c",template.replace(hook,replacement),str(launcher),"--copter"])
        while not (stage/"path").exists() and job.poll() is None: time.sleep(.2)
        guest=Path((stage/"path").read_text()); sample(guest,job,target)
        rc=job.wait(timeout=180)
        collect(guest,target)
        (target/"guest-status.json").write_text(json.dumps({"exit":rc})+"\n")
        return rc


def collect(guest,target):
    for n in ("release.log","observation.log","initial-user-config.xml","outcome.txt","capture.sh","windows-final.txt","copter.log"):
        if (guest/n).exists(): shutil.copyfile(guest/n,target/n)
    for pic in list(guest.glob("sample-*.xwd"))+[guest/"screen-final.xwd"]:
        if pic.is_file(): subprocess.run(["convert",pic,target/(pic.stem+".png")],check=True)
    for item in (guest/"telemetry").glob("*.tlog"):
        with item.open("rb") as src,gzip.open(target/"vehicle.tlog.gz","wb") as dest: shutil.copyfileobj(src,dest)
    app=Path((guest/"extracted-path.txt").read_text().strip())
    subprocess.run([sys.executable,ROOT/"gui-original-mono-evidence-20261122/runtime/compare_archive.py",ROOT/"mission-planner-portable.zip",app,target/"archive-comparison.json"],check=True)


if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--collect":
        collect(Path(sys.argv[2]),Path(sys.argv[3]))
        raise SystemExit(0)
    raise SystemExit(run(Path(sys.argv[1])))
