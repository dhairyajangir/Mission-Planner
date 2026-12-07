"""Run two release controls with the Windows comparator's UI loop in the private Mono guest."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
REPO=HERE.parent
NATIVE=REPO/"copter-adsb-native-page-paint"
GUEST=Path("/tmp/mission-planner-original-gui-nov21/root")

def once(source, before, after):
    assert source.count(before)==1, before
    return source.replace(before, after)

def probe_source():
    source=(NATIVE/"PagePaint.cs").read_text()
    start=source.index("            var name=new StringBuilder(256);")
    end=source.index("            Thread.CurrentThread.CurrentCulture",start)
    source=once(source,source[start:end],'''            if(Environment.GetEnvironmentVariable("DISPLAY")!=":29")
                throw new Exception("Expected isolated Xvfb display :29");
''')
    source=once(source,"        var all=Tree(page).ToList();",'''        var origin=page.PointToScreen(Point.Empty);
        File.WriteAllText(stage+"-origin.txt",origin.X+" "+origin.Y);
        File.Copy("/tmp/framebuffer/Xvfb_screen0",stage+"-screen.xwd",true);
        File.WriteAllLines(stage+"-label-style.tsv",Tree(page).OfType<Label>().Select(l =>
            String.Join("\\t",new object[]{l.Name,TextLine(l.Text),l.ForeColor.ToArgb().ToString("X8"),
                l.BackColor.ToArgb().ToString("X8"),l.Font.Name,l.Font.Size,l.TextAlign})));
        var all=Tree(page).ToList();''')
    return source

def transport_source():
    s=(NATIVE/"replay.py").read_text()
    # The reference module has Windows-only types. Reuse only the platform-independent fixture function.
    import ast
    tree=ast.parse(s)
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="transport")
    scope={"ROOT":REPO}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(NATIVE/"replay.py"),"exec"),scope)
    return scope["transport"]()

def run(target):
    with tempfile.TemporaryDirectory(prefix="adsb-component-") as folder:
        work=Path(folder)
        with ZipFile(REPO/"mission-planner-portable.zip") as z:
            for n in z.namelist():
                if "/" not in n and (n.lower().endswith(".dll") or n in ("MissionPlanner.exe","MissionPlanner.exe.config","ParameterMetaDataBackup.xml")):
                    (work/n).write_bytes(z.read(n))
        shutil.copyfile(work/"MissionPlanner.exe.config",work/"probe.exe.config")
        (work/"PagePaint.cs").write_text(probe_source())
        (work/"MemorySerial.cs").write_text(transport_source())
        command=[GUEST/"usr/bin/bwrap","--die-with-parent","--new-session","--unshare-all","--cap-drop","ALL","--clearenv",
            "--ro-bind",GUEST,"/","--proc","/proc","--dev","/dev","--tmpfs","/tmp","--tmpfs","/home/test",
            "--tmpfs","/var/lib/xkb","--bind",work,"/opt/mp","--tmpfs","/evidence","--ro-bind",HERE/"capture.sh","/evidence/capture.sh",
            "--chdir","/opt/mp","--setenv","HOME","/home/test","--setenv","USER","test","--setenv","LANG","C.UTF-8",
            "--setenv","PATH","/usr/bin:/bin","--setenv","DISPLAY",":29","--setenv","LIBGL_ALWAYS_SOFTWARE","1",
            "/bin/bash","/evidence/capture.sh"]
        try:
            subprocess.run(command,check=True,timeout=120)
        except Exception:
            for name in ("compile.log","error.txt","release.log","xvfb.log"):
                f=work/name
                if f.exists(): print(name,f.read_text(errors="replace")[-1700:],file=sys.stderr)
            raise
        target.mkdir(exist_ok=True)
        for name in ("facts.tsv","mono-version.txt","interfaces.txt","mandatory-origin.txt","adsb-origin.txt",
                    "mandatory-requested.png","adsb-requested.png","release.log","mandatory-label-style.tsv","adsb-label-style.tsv"):
            shutil.copyfile(work/name,target/name)
        for stage in ("mandatory","adsb"):
            subprocess.run(["convert",work/(stage+"-screen.xwd"),target/(stage+"-screen.png")],check=True)

def replay():
    with tempfile.TemporaryDirectory(prefix="adsb-comparison-") as folder:
        fresh=Path(folder)
        run(fresh)
        for name in ("facts.tsv","mandatory-origin.txt","adsb-origin.txt","mandatory-label-style.tsv","adsb-label-style.tsv"):
            assert (HERE/name).read_text(encoding="utf-8-sig")== (fresh/name).read_text(encoding="utf-8-sig"),name
        for stage in ("mandatory","adsb"):
            for kind in ("screen","requested"):
                name=stage+"-"+kind+".png"
                def pixels(path):
                    return subprocess.check_output(["convert",path,"-alpha","off","-depth","8","RGB:-"])
                assert pixels(HERE/name)==pixels(fresh/name),name
    print("Both stages reproduced their captured events, geometry, label styles and screenshot pixels.")

if __name__=="__main__":
    if sys.argv[1:]==["--replay"]:
        replay()
    elif sys.argv[1:]==["--capture"]:
        run(HERE)
    else:
        raise SystemExit("Choose --replay or --capture")
