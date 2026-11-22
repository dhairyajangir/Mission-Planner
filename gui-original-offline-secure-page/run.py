"""Capture the initial Secure setup page using the disconnected stock-release guest."""
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent


if __name__ == "__main__":
    run = runpy.run_path(str(HERE.parent / "gui-original-offline-terminal-page/run.py"))["run"]
    run(Path(sys.argv[1]), actions=HERE / "actions.sh")
