"""Use the known single-CPU guest with the link-peripheral navigation sequence."""
import os
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
shared = runpy.run_path(str(HERE.parent / "gui-original-copter-air-flow/run.py"))["run"]

if __name__ == "__main__":
    cpus = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpus[-1] if "--last-cpu" in sys.argv[2:] else cpus[0]})
    # Only the scenario-specific action script lives in this directory.
    shared.__globals__["HERE"] = HERE
    shared(Path(sys.argv[1]))
