"""Check the packaged helper and the captured Wine result without starting either."""
import gzip
import hashlib
from pathlib import Path
import re
import struct
from xml.etree import ElementTree
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OBS = HERE / "observation"
EXE_SHA = "c20a5d3f5be543a8e73cd25f9dbf14aa0fc4ba1fdc249ee4ff91d159d174d0ea"


def verify():
    with ZipFile(ROOT / "mission-planner-portable.zip") as release:
        binary = release.read("Drivers/DPInstx64.exe")
        xml = ElementTree.fromstring(release.read("Drivers/dpinst.xml"))
    assert hashlib.sha256(binary).hexdigest() == EXE_SHA
    assert binary == (ROOT / "mission-planner-1.3.83-source/Drivers/DPInstx64.exe").read_bytes()
    assert all(value.encode("utf-16le") in binary for value in (
        "/? | /h | /help \t Shows this help.", "Microsoft Corporation", "Driver Package Installer (DPInst)"))
    assert b'level="highestAvailable"' in binary and xml.find("quietInstallStrict") is not None
    assert xml.findtext("search/subDirectory") == "*"

    assert (OBS / "result.txt").read_text().splitlines() == [
        "No helper window identified", "Wine launcher exited with status 91"]
    tree = (OBS / "window-tree.txt").read_text().lower()
    assert "9 children:" in tree and "explorer.exe" in tree and "dpinst" not in tree
    captured = gzip.decompress((OBS / "last.xwd.gz").read_bytes())
    assert hashlib.sha256(captured).hexdigest() == "ccfc6a355fb64d17604443e9ade3215a4d80690ca26b941b9fa87dee8f8baa2d"
    header = struct.unpack(">25I", captured[:100])
    assert header[1:6] == (7, 2, 24, 1280, 900) and header[11:13] == (32, 5120)
    pixels = captured[header[0] + header[19] * 12:]
    assert len(pixels) == 900 * 5120 and not any(pixels)
    before = (OBS / "drivers-before.txt").read_bytes()
    assert len(before.splitlines()) == 30 and before == (OBS / "drivers-final.txt").read_bytes()
    assert (OBS / "payloads.txt").read_text().splitlines() == [".", "..", "DPInstx64.exe"]
    assert re.findall(r"(?m)^\s*([\w.-]+):", (OBS / "interfaces.txt").read_text()) == ["lo"]
    assert set((OBS / "devices.txt").read_text().split()) == {
        "core", "fd", "full", "null", "ptmx", "pts", "random", "shm", "stderr", "stdin",
        "stdout", "tty", "urandom", "zero"}
    trace = gzip.decompress((OBS / "helper.log.gz").read_bytes())
    assert b"Unhandled token information class 26" in trace and b"WINEBUS" in trace


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    verify()
    print("Embedded help option confirmed. Wine exited 91; no helper display captured. "
          "All 30 inventoried guest driver files matched.")
