"""Copy the bounded, unsuccessful private-display observation for offline review."""
import gzip
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def collect(work):
    obs = work / "obs"
    assert (obs / "result.txt").read_text().splitlines() == [
        "No helper window identified", "Wine launcher exited with status 91"]
    assert (obs / "observe.sh").read_bytes().replace(b"\r\n", b"\n") == (
        HERE / "observe.sh").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256((work / "only/DPInstx64.exe").read_bytes()).hexdigest() == (
        "c20a5d3f5be543a8e73cd25f9dbf14aa0fc4ba1fdc249ee4ff91d159d174d0ea")
    output = HERE / "observation"
    output.mkdir(exist_ok=True)
    for name in ("result.txt", "window-tree.txt", "drivers-before.txt", "drivers-final.txt",
                 "devices.txt", "interfaces.txt", "payloads.txt", "helper.log", "last.xwd"):
        data = (obs / name).read_bytes()
        if name in ("helper.log", "last.xwd"):
            (output / (name + ".gz")).write_bytes(gzip.compress(data, mtime=0))
        else:
            (output / name).write_bytes(data)


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
