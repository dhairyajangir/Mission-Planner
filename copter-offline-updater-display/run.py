"""Use the existing Ubuntu-E filesystem with a private X server and a disposable two-file fixture."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WORK = Path("/tmp/mission-planner-original-gui-nov21")


def run():
    with tempfile.TemporaryDirectory(dir=WORK, prefix="updater-fixture-") as scratch:
        directory = Path(scratch)
        fixture = directory / "fixture"
        output = directory / "output"
        fixture.mkdir()
        output.mkdir()
        with zipfile.ZipFile(REPO / "mission-planner-portable.zip") as archive:
            for name in ("Updater.exe", "Updater.exe.config"):
                (fixture / name).write_bytes(archive.read(name))
        shutil.copyfile(HERE / "capture.sh", output / "capture.sh")
        root = WORK / "root"
        proc = subprocess.run([root / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
                               "--cap-drop", "ALL", "--clearenv", "--ro-bind", root, "/", "--proc", "/proc",
                               "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home/test", "--tmpfs", "/var/lib/xkb",
                               "--bind", fixture, "/opt/mp", "--bind", output, "/evidence", "--chdir", "/opt/mp",
                               "--setenv", "HOME", "/home/test", "--setenv", "LANG", "C.UTF-8",
                               "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "DISPLAY", ":78",
                               "/bin/bash", "/evidence/capture.sh"])
        for file in output.iterdir():
            if file.suffix == ".xwd":
                subprocess.run(["convert", file, HERE / (file.stem+".png")], check=True)
            elif file.name not in ("capture.sh", "xvfb.log"):
                shutil.copyfile(file, HERE / file.name)
        proc.check_returncode()


if __name__ == "__main__":
    run()
