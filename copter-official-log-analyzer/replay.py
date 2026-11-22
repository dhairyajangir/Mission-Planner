"""Run the pinned Windows helper on the retained Mission Planner text log."""

import argparse
import ctypes
import hashlib
import os
from pathlib import Path, PureWindowsPath
import shutil
import stat
import subprocess
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "sitl-evidence/nonempty-log-probe/converted.log"
ZIP_HASH = "90af7b084947ccc4d2d231f9abdeca83956a87434a887ef58f906b1bc32d5ca5"
INPUT_HASH = "2a09825386071ec0a636c61edbf6296d10e189fe440835ef253c21063b1d7576"
RUNNER_HASH = "7c42fd81ed2d5794d0e719195ed99203cbac635a3363c9eb27fc25f6f1ca8a72"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unpack(path, destination):
    if digest(path) != ZIP_HASH:
        raise ValueError("Unexpected archive SHA-256")
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) != 1110 or sum(e.file_size for e in entries) != 56434008:
            raise ValueError("Unexpected member inventory")
        seen = set()
        for entry in entries:
            name = PureWindowsPath(entry.filename)
            if (name.anchor or ".." in name.parts or ":" in entry.filename
                    or stat.S_ISLNK(entry.external_attr >> 16) or name in seen
                    or any(PureWindowsPath(part).is_reserved() for part in name.parts)):
                raise ValueError(f"Unsafe or duplicate member: {name}")
            seen.add(name)
        archive.extractall(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("output", type=Path, help="New directory for the report and streams")
    args = parser.parse_args()
    if os.name != "nt" or digest(SOURCE) != INPUT_HASH:
        raise ValueError("Requires Windows and the retained text conversion")
    args.output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="mp-analyzer-") as temp:
        scratch = Path(temp)
        bundle = scratch / "bundle"
        unpack(args.zip, bundle)
        runner = bundle / "runner.exe"
        if digest(runner) != RUNNER_HASH:
            raise ValueError("Unexpected runner")
        logfile = scratch / "copter.log"
        shutil.copyfile(SOURCE, logfile)
        report = scratch / "copter.log.xml"
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
        process = subprocess.run(
            [str(runner), "-x", str(report), "-s", str(logfile)],
            cwd=bundle, stdin=subprocess.DEVNULL, capture_output=True, timeout=180,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        for name, data in [("stdout.txt", process.stdout), ("stderr.txt", process.stderr)]:
            (args.output / name).write_bytes(data)
        print(f"exit={process.returncode}, stdout={len(process.stdout)}, stderr={len(process.stderr)}")
        process.check_returncode()
        if digest(logfile) != INPUT_HASH:
            raise ValueError("Local input changed")
        shutil.copyfile(report, args.output / "report.xml")


if __name__ == "__main__":
    main()
