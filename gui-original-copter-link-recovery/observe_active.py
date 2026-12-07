"""Drive one existing private relay while reading only its matched Xvfb framebuffer."""
import argparse
import os
from pathlib import Path
import shutil
import time

from run import disarmed


def capture(scratch):
    session = scratch.resolve(strict=True)
    expected = Path("/tmp/mission-planner-original-gui-nov21/results")
    assert session.parent == expected and session.name.startswith("sensors-")
    owners = []
    for process in Path("/proc").glob("[0-9]*"):
        try:
            if (process / "comm").read_text().strip() == "Xvfb" and os.path.samefile(process / "root/evidence", session):
                owners.append(process)
        except (FileNotFoundError, PermissionError):
            continue
    assert len(owners) == 1, owners
    framebuffer = owners[0] / "root/tmp/framebuffer/Xvfb_screen0"
    assert framebuffer.stat().st_size >= 4096000
    assert disarmed((session / "down-1.bin").read_bytes())
    def events():
        return (session / "link.log").read_text()
    assert "GUI_SESSION 1" in events() and "WITHHOLD" not in events() and not (session / "pause").exists()
    def snapshot(label):
        stamp = time.time()
        shutil.copyfile(framebuffer, session / ("external-" + label + ".xwd"))
        with (session / "external-times.tsv").open("a") as log:
            print(label, f"{stamp:.6f}", sep="\t", file=log)
        print(label, stamp, flush=True)
    def waitfor(marker):
        for _ in range(100):
            if marker in events(): return
            time.sleep(.1)
        raise RuntimeError(marker)
    snapshot("healthy")
    (session / "disarmed-confirmed").touch()
    (session / "pause").touch(exist_ok=False)
    waitfor("WITHHOLD 1")
    time.sleep(15)
    snapshot("stale")
    (session / "drop").touch(exist_ok=False)
    waitfor("CLOSE_GUI 1")
    time.sleep(4)
    snapshot("closed")
    (session / "restore").touch(exist_ok=False)
    waitfor("ENABLE_NEW_GUI 2")
    time.sleep(12)
    snapshot("after-enable")
    for _ in range(50):
        if "GUI_SESSION 2" in events():
            time.sleep(8)
            snapshot("second-session")
            return
        time.sleep(1)
    snapshot("no-second-session")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch", type=Path)
    capture(parser.parse_args().scratch)
