"""Verify the x86 package and offline observation. Never starts Wine or a helper."""
import gzip
import hashlib
from pathlib import Path
import re
import struct
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
OBS = HERE / "observation"
EXE_SHA = "4478f6fcfd2fc9be012668592bfbf6838a115d983f9d30171669b20cafe529b9"
TEXT = ("architecture.txt", "inputs.sha256", "result.txt", "window-tree.txt", "devices.txt",
        "interfaces.txt", "payloads.txt", "drivers-before.txt", "drivers-final.txt")


def retain(work):
    assert work.name == "mp-driver-x86-help-lfgMuzzp"
    assert hashlib.sha256((work / "only/DPInstx86.exe").read_bytes()).hexdigest() == EXE_SHA
    OBS.mkdir(exist_ok=True)
    for name in TEXT + ("last.xwd", "helper.log"):
        data = (work / "obs" / name).read_bytes()
        if name in TEXT:
            (OBS / name).write_bytes(data)
        else:
            (OBS / (name + ".gz")).write_bytes(gzip.compress(data, mtime=0))


def verify():
    with ZipFile(HERE.parent / "mission-planner-portable.zip") as release:
        b = release.read("Drivers/DPInstx86.exe")
    assert hashlib.sha256(b).hexdigest() == EXE_SHA
    assert b == (HERE.parent / "mission-planner-1.3.83-source/Drivers/DPInstx86.exe").read_bytes()
    pe, = struct.unpack_from("<I", b, 60)
    assert b[pe:pe + 4] == b"PE\x00\x00"
    assert struct.unpack_from("<H", b, pe + 4) == (0x14c,)
    assert struct.unpack_from("<H", b, pe + 24) == (0x10b,)
    assert "/? | /h | /help \t Shows this help.".encode("utf-16le") in b
    machine = (OBS / "architecture.txt").read_text()
    assert "ELF 32-bit LSB" in machine and "PE32 executable (GUI) Intel 80386" in machine
    assert "syswow64/ntdll.dll" in machine and EXE_SHA in (OBS / "inputs.sha256").read_text()
    assert (OBS / "result.txt").read_text().splitlines() == [
        "No helper window identified", "Wine launcher exited with status 91"]
    tree = (OBS / "window-tree.txt").read_text().lower()
    assert "explorer.exe" in tree and "dpinst" not in tree
    image = gzip.decompress((OBS / "last.xwd.gz").read_bytes())
    header = struct.unpack(">25I", image[:100])
    assert header[1:6] == (7, 2, 24, 1280, 900)
    pixels = image[header[0] + 12 * header[19]:]
    assert len(pixels) == 1280 * 900 * 4 and not any(pixels)
    before = (OBS / "drivers-before.txt").read_bytes()
    assert before == (OBS / "drivers-final.txt").read_bytes() and len(before.splitlines()) == 30
    assert (OBS / "payloads.txt").read_text().splitlines() == [".", "..", "DPInstx86.exe"]
    assert re.findall(r"(?m)^\s*([\w.-]+):", (OBS / "interfaces.txt").read_text()) == ["lo"]
    assert "Unhandled token information class 26" in gzip.decompress(
        (OBS / "helper.log.gz").read_bytes()).decode()
    print("x86 PE help option and 32-bit Wine runtime verified. Exit 91, black framebuffer, "
          "no helper window identified, 30 guest driver files unchanged.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    if len(sys.argv) == 3 and sys.argv[1] == "--retain":
        retain(Path(sys.argv[2]))
    elif len(sys.argv) != 1:
        raise SystemExit("Use verify.py, or --retain with the original private capture directory")
    verify()
