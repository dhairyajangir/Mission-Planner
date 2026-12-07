"""Recover the Errors-only toggle from the original completed GUI session."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
GUI = HERE.parent / "gui-original-copter-log-browser"


def pixels(file):
    return subprocess.check_output(["convert", str(file), "-depth", "8", "rgb:-"])


def recover(session, output):
    for name in ("observation.log", "archive-comparison.json"):
        if (session / name).read_text() != (GUI / name).read_text():
            raise ValueError(f"Run identity mismatch: {name}")
    for label in ("gps-alt-time", "clean-time-graph"):
        if pixels(session / f"screen-{label}.xwd") != pixels(GUI / f"{label}.png"):
            raise ValueError(f"Reference frame mismatch: {label}")
    source = session / "screen-hide-errors.xwd"
    converted = subprocess.check_output(["convert", str(source), "-strip", "png:-"])
    with output.open("xb") as result:
        result.write(converted)
    return {"run": session.name, "xwd_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "rgb_sha256": hashlib.sha256(pixels(output)).hexdigest()}


if __name__ == "__main__":
    print(json.dumps(recover(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True))
