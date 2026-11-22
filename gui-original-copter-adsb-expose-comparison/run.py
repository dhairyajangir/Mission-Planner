"""Observe an ordinary local whole-window exposure after the stock ADS-B page returns."""
import gzip
import json
from pathlib import Path
import shlex
import struct
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
WORK=Path("/tmp/mission-planner-original-gui-nov21")


def prepare(host_pixels=False):
    source=(ROOT/"gui-original-copter-adsb-thread-samples/long-window/capture.sh").read_text()
    prefix=source.split('if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then\n    sleep 38')[0]
    old,=[line for line in prefix.splitlines() if "<AutoConnect>" in line]
    prefix=prefix.replace(old,"            printf '<AutoConnect>[]</AutoConnect><comport>TCP</comport>\\n'")
    exposure=(HERE/"exposure.sh").read_text()
    if host_pixels:
        before,rest=exposure.split("python3 - <<'PY'\n",1)
        _,after=rest.split("\nPY\n",1)
        exposure=before+"cp /tmp/framebuffer/Xvfb_screen0 /evidence/covered-probe.bin\n"+after
    return prefix+(HERE/"navigation.sh").read_text()+exposure


def covered_pixels(path):
    raw=path.read_bytes()
    fields=struct.unpack(">25I",raw[:100])
    size,version,fmt,depth,w,h,xoff,order,unit,bitorder,pad,bpp,stride,visual,red,green,blue,bpr,entries,ncolors,*rest=fields
    assert (version,fmt,w,h,bpp)==(7,2,1280,800,32)
    base=size+ncolors*12
    out=["x\ty\trgb"]
    for x,y in [(100,110),(350,180),(700,260),(1140,620),(1230,720)]:
        off=base+y*stride+x*4
        word=int.from_bytes(raw[off:off+4],"little" if order==0 else "big")
        r,g,b=[(word & mask)//(mask & -mask) for mask in (red,green,blue)]
        out.append(f"{x}\t{y}\t{r:02x}{g:02x}{b:02x}")
    return "\n".join(out)+"\n"


def run(host_pixels=False):
    destination=HERE/"comparison" if host_pixels else HERE
    destination.mkdir(exist_ok=True)
    launcher=ROOT/"research-tools/observe-original-copter-sensors.sh"
    template=launcher.read_text()
    hook='cp "$evidence/capture.sh" "$out/capture.sh"'
    assert template.count(hook)==1
    with tempfile.TemporaryDirectory(prefix="adsb-expose-",dir=WORK) as temp:
        stage=Path(temp)
        (stage/"capture.sh").write_text(prepare(host_pixels))
        inject=f'cp {shlex.quote(str(stage/"capture.sh"))} "$out/capture.sh"\nprintf "%s" "$out" > {shlex.quote(str(stage/"path"))}'
        job=subprocess.run(["bash","-c",template.replace(hook,inject),str(launcher),"--copter"])
        guest=Path((stage/"path").read_text())
        if host_pixels and (guest/"covered-probe.bin").is_file():
            (destination/"covered-pixels.tsv").write_text(covered_pixels(guest/"covered-probe.bin"))
        for glob in ("capture.sh","observation.log","release.log","copter.log","initial-user-config.xml",
                     "windows-*.txt","outcome.txt","geometry-*.txt","covered-pixels.tsv","cover.log"):
            for f in guest.glob(glob):
                shutil.copyfile(f,destination/f.name)
        for f in guest.glob("*.xwd"):
            if f.stat().st_size:
                subprocess.run(["convert",f,destination/(f.stem+".png")],check=True)
        for item in (guest/"telemetry").glob("*.tlog"):
            with item.open("rb") as src,gzip.open(destination/"vehicle.tlog.gz","wb") as dest:
                shutil.copyfileobj(src,dest)
        app=Path((guest/"extracted-path.txt").read_text().strip())
        subprocess.run([sys.executable,ROOT/"gui-original-mono-evidence-20261122/runtime/compare_archive.py",
                        ROOT/"mission-planner-portable.zip",app,destination/"archive-comparison.json"],check=True)
        (destination/"guest-status.json").write_text(json.dumps({"exit":job.returncode})+"\n")
        return job.returncode


if __name__=="__main__":
    sys.exit(run("--host-pixels" in sys.argv[1:]))
