"""Capture the two ordinary menu pages in a new isolated release guest."""
import os
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent

if __name__ == "__main__":
    from tempfile import TemporaryDirectory

    shared = runpy.run_path(str(HERE.parent/"gui-original-copter-air-flow/run.py"))["run"]
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    # Use the observed stock menu's text and X geometry to scroll to each row.
    menu = (HERE.parent/"gui-original-copter-link-peripherals/actions.sh").read_text().split("menu_row 'Bluetooth Setup'")[0]
    with TemporaryDirectory() as temp:
        staging = Path(temp)
        (staging/"actions.sh").write_text(menu + (HERE/"actions.sh").read_text())
        shared.__globals__["HERE"] = staging
        shared(Path(sys.argv[1]))
