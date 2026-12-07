"""Run a display-only comparison with the stock controls in the prepared isolated Mono guest."""
from pathlib import Path
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
prior = ROOT / "copter-adsb-mono-page-paint"
spec = importlib.util.spec_from_file_location("original_comparator",prior/"run-guest.py")
base = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(base)


def run(target):
    target.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="adsb-heading-") as temp:
        work = Path(temp)
        with ZipFile(ROOT/"mission-planner-portable.zip") as z:
            for name in z.namelist():
                if "/" not in name and (name.lower().endswith(".dll") or name in ("MissionPlanner.exe","MissionPlanner.exe.config","ParameterMetaDataBackup.xml")):
                    (work/name).write_bytes(z.read(name))
        shutil.copyfile(work/"MissionPlanner.exe.config",work/"probe.exe.config")
        (work/"MemorySerial.cs").write_text(base.transport_source())
        source = base.probe_source()
        source = base.once(source,"    void Run()", (HERE/"stages.cs.inc").read_text()+"\n    void Run()")
        a = source.index("                if(stage==0)")
        b = source.index("            };",a)
        (work/"PagePaint.cs").write_text(source[:a] + (HERE/"sequence.cs.inc").read_text()+"\n"+source[b:])
        # Reuse the exact executable, X display and compiler configuration of the earlier offline comparator.
        command = [base.GUEST/"usr/bin/bwrap","--die-with-parent","--new-session","--unshare-all","--cap-drop","ALL","--clearenv",
                   "--ro-bind",base.GUEST,"/","--proc","/proc","--dev","/dev","--tmpfs","/tmp","--tmpfs","/home/test",
                   "--tmpfs","/var/lib/xkb","--bind",work,"/opt/mp","--tmpfs","/evidence",
                   "--ro-bind",prior/"capture.sh","/evidence/capture.sh","--chdir","/opt/mp",
                   "--setenv","HOME","/home/test","--setenv","USER","test","--setenv","LANG","C.UTF-8",
                   "--setenv","PATH","/usr/bin:/bin","--setenv","DISPLAY",":29","--setenv","LIBGL_ALWAYS_SOFTWARE","1",
                   "/bin/bash","/evidence/capture.sh"]
        try:
            subprocess.run(command,check=True,timeout=120)
        finally:
            for name in ("compile.log","error.txt","release.log","facts.tsv","mono-version.txt","interfaces.txt"):
                if (work/name).exists(): shutil.copyfile(work/name,target/name)
        for path in sorted(work.glob("*.xwd")):
            subprocess.run(["convert",path,target/(path.stem+".png")],check=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
