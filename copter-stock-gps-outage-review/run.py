"""Open a real archived DataFlash file using the stock DATA Review a Log command in Ubuntu-E."""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "gui-original-copter-log-browser"
CASES = {"outage": "archive-copter-gps-loss", "control": "archive-copter-flight-3"}
WORK = Path("/tmp/mission-planner-original-gui-nov21/results")


def launch(case):
    loader = importlib.util.spec_from_file_location("stock_browser", BASE / "run.py")
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    module.ARCHIVE = ROOT / "mission-planner-portable.zip"
    module.SAMPLE = ROOT / "sitl-evidence" / CASES[case] / "logs/00000001.BIN"
    cpus = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpus[-1] if case == "outage" else cpus[0]})
    # Increase startup polling only in the disposable guest script. The stock
    # release and the shared launcher stay untouched.
    with tempfile.TemporaryDirectory(prefix="gps-review-startup-") as scratch:
        base = Path(scratch)
        (base / "disconnected").mkdir()
        (base / "runtime").symlink_to(module.BASE / "runtime", target_is_directory=True)
        script = (module.BASE / "disconnected/capture.sh").read_text()
        script = script.replace("i<30;i++", "i<600;i++").replace("i<100;i++", "i<480;i++")
        (base / "disconnected/capture.sh").write_text(script)
        module.BASE = base
        module.launch()


def column(path):
    # Sample the tree's text, omitting the +/- and checkbox decorations.
    return subprocess.check_output(["convert", path, "-crop", "64x496+1134+22", "+repage", "-depth", "8", "rgb:-"])


def gps_row(path):
    reference = column(BASE / "parsed.png")
    width = 64 * 3
    pattern = reference[(297-22)*width:(311-22)*width]
    actual = column(path)
    for y in range(0, 480):
        if actual[y*width:y*width+len(pattern)] == pattern:
            return y + 22 + 7
    raise RuntimeError("No matching GPS label in the displayed message tree")


def review(case, output=None):
    dest = Path(output).resolve() if output else HERE / case
    if dest.exists():
        raise FileExistsError(dest)
    proc = subprocess.Popen([sys.executable, "-B", __file__, case, "--guest"], stdout=subprocess.PIPE, text=True)
    run_id = proc.stdout.readline().strip()
    session = WORK / run_id
    print(case, session, flush=True)
    if not run_id.startswith("logbrowse-"):
        raise RuntimeError("Missing launch ID")
    step = 0

    def screen(label, seconds=120):
        path = session / ("screen-" + label + ".xwd")
        for _ in range(seconds * 2):
            if path.exists() and path.stat().st_size >= 1280 * 800 * 4:
                return path
            if proc.poll() is not None:
                raise RuntimeError("Stock GUI exited early")
            time.sleep(.5)
        raise RuntimeError("Timed out waiting for " + label)

    def action(label, kind, x=0, y=0):
        nonlocal step
        step += 1
        with (session / ("action-" + str(step))).open("x") as f:
            print(kind, x, y, label, file=f)
        if kind != "done":
            return screen(label)

    try:
        screen("startup", 900)
        action("last-tabs", "repeat", 376, 385)
        action("earlier-tabs", "click", 358, 385)
        action("end-tabs", "repeat", 376, 385)
        action("dataflash", "click", 128, 397)
        action("review-log", "click", 251, 439)
        action("filename", "filename")
        action("open", "click", 867, 531)
        # The stock Scanning File dialog can remain up well after Open.
        # Wait for the filename-bearing completed browser before reading its tree.
        for wait in range(24):
            label = "load-" + str(wait)
            action(label, "observe")
            tree = (session / ("windows-" + label + ".txt")).read_text()
            if "Log Browser - downloaded.bin" in tree and '"Scanning File"' not in tree:
                break
            time.sleep(12)
        else:
            raise RuntimeError("Stock Log Browser did not finish scanning the archive")
        for attempt in range(10):
            parsed = action("parsed-" + str(attempt), "observe")
            try:
                row = gps_row(parsed)
                break
            except RuntimeError:
                if attempt == 9:
                    raise
        print(case, "GPS row", row, flush=True)
        action("gps", "click", 1105, row)
        action("instance", "click", 1124, row + 16)
        action("status", "click", 1164, row + 64)
        action("no-modes", "click", 826, 548)
        action("no-errors", "click", 884, 548)
        action("no-events", "click", 1000, 548)
        action("no-messages", "click", 944, 548)
        final = action("graph", "observe")
        release = (session / "release.log").read_text(errors="replace")
        if "GraphItem: GPS Status 0" not in release:
            raise RuntimeError("Expected field missing from release log")
    finally:
        action("finish", "done")
        proc.wait(timeout=900)
    if proc.returncode:
        raise RuntimeError("Capture exited " + str(proc.returncode))
    dest.mkdir(exist_ok=False)
    for name, path in [("dataflash", session / "screen-dataflash.xwd"), ("fields", session / "screen-instance.xwd"), ("graph", final)]:
        subprocess.run(["convert", path, dest / (name+".png")], check=True)
    for filename in ("archive-comparison.json", "observation.log", "initial-user-config.xml"):
        shutil.copyfile(session / filename, dest / filename)
    tree = (session / "windows-graph.txt").read_text()
    (dest / "window.txt").write_text("\n".join(x.strip() for x in tree.splitlines() if "Log Browser" in x) + "\n")
    (dest / "release-excerpt.log").write_text("\n".join(x for x in release.splitlines() if any(s in x for s in
        ("appload time", "/evidence/downloaded.bin", "GraphItem: GPS Status 0", "Graphing GPS - Status", "GraphItem_GetList GPS Status 0"))) + "\n")
    print(case, "retained", dest, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--guest", action="store_true")
    parser.add_argument("--output", type=Path, help="New directory for a repeat observation")
    args = parser.parse_args()
    if args.guest:
        launch(args.case)
    else:
        review(args.case, args.output)
