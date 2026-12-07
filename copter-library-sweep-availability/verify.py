"""Check the archived original GDB record and independently rebuild the host comparison."""
import csv
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SENSOR = ROOT / "ardupilot-source/ardupilot-master/libraries/AP_TemperatureSensor"
SWEEP = ROOT / "sitl-evidence/aerial-gdb-library-sweep"
SOURCE = {
    "AP_TemperatureSensor.cpp": ("ef21000d85410cedc63696a5519ac43188ac32341bf745ccad450b273b2b3a08", [(377, 393), (395, 401), (404, 412), (414, 417)]),
    "AP_TemperatureSensor_Analog.cpp": ("d395c18f9d406f9daabb86fb339ec661e76ad6704a49bf89404594ed84f5d154", [(81, 102)]),
    "AP_TemperatureSensor_Backend.cpp": ("2b8b2f3003296d66b7d7a6a39fecdb4101473ffea08872fe3a25cbeb5166c656", [(52, 55), (74, 83), (85, 159)]),
}
ARCHIVE = {
    "copter-functions.txt": "2fc9ae1d6cfe8c6b5ddc3ac2e630b66a30d95c86210b05dc0766b602b842ac13",
    "copter-gdb.txt": "d7bfba228f134141255763e680f9af9359f91e758d65f72d99fccba66aa5d1c9",
    "copter-hits.csv": "6d8fd8228d9762500f9cfa9c0a6b9e778a4519b253d8523ba24835da28ca15c1",
}


def pinned(path, digest):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Pinned input changed: {path}")
    return data


def check_history():
    files = {name: pinned(SWEEP / name, digest).decode() for name, digest in ARCHIVE.items()}
    symbol = "AP_TemperatureSensor::update"
    assert files["copter-functions.txt"].splitlines().count(symbol) == 1
    assert re.search(r"^47\s+breakpoint\s+keep y\s+0x[0-9a-f]+ <AP_TemperatureSensor::update\(\)>\n\s*breakpoint already hit 962 times$", files["copter-gdb.txt"], re.M)
    hits = [r for r in csv.DictReader(files["copter-hits.csv"].splitlines()) if r["function"] == symbol]
    assert len(hits) == 1 and hits[0]["library"] == "AP_TemperatureSensor" and hits[0]["hits"] == "962"


def host_output(compiler):
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        blocks = []
        for name, (digest, ranges) in SOURCE.items():
            lines = pinned(SENSOR / name, digest).splitlines(keepends=True)
            blocks.extend(b"".join(lines[start - 1:end]) for start, end in ranges)
        (work / "stock_methods.inc").write_bytes(b"\n".join(blocks))
        exe = work / ("probe.exe" if os.name == "nt" else "probe")
        link_flags = ["-static"] if os.name == "nt" else []
        subprocess.run([compiler, "-std=c++11", "-O0", *link_flags, "-I", str(work), str(HERE / "bench.cpp"), "-o", str(exe)], check=True, timeout=45)
        return subprocess.check_output([str(exe)], text=True, timeout=10)


def expected_rows():
    # Cumulative counts and externally readable values checked independently of C++ output.
    times = [100, 5099, 5100, 5101]
    volts = [2, 3, 3, 4]
    for trial in ["always_present", "interrupted"]:
        for i, ms in enumerate(times):
            absent = trial == "interrupted" and i in (1, 2)
            reads = [1, 1, 1, 2][i] if trial == "interrupted" else i + 1
            newest = 100 if absent else ms
            temp = 21 if absent else [21, 31, 31, 41][i]
            ok = int(not (absent and ms == 5100))
            yield [trial, ms, int(not absent), volts[i], i + 1, reads, newest, temp, ok, ok, temp if ok else -999]


if __name__ == "__main__":
    if sys.flags.optimize:
        raise ValueError("Enable assertions for verification")
    check_history()
    compiler = os.environ.get("CXX")
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
        if not compiler:
            installed = sorted(Path("C:/tools/llvm-mingw").glob("*/bin/clang++.exe"))
            if installed:
                compiler = str(installed[-1])
    compiler = compiler or shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        raise RuntimeError("A host C++11 compiler is required")
    result = host_output(compiler)
    expected = [[str(v) for v in row] for row in expected_rows()]
    actual = list(csv.reader(result.splitlines()))
    assert actual[0] == "trial,ms,pin_available,volts,set_pin_calls,voltage_reads,last_ms,stored_C,healthy,read_ok,returned_C".split(",")
    assert actual[1:] == expected, actual
    captured = HERE / "observations.csv"
    if sys.argv[1:] == ["--capture"]:
        with captured.open("x", encoding="utf-8", newline="\n") as f:
            f.write(result)
        print(subprocess.check_output([compiler, "--version"], text=True).splitlines()[0])
    assert captured.read_text(encoding="utf-8") == result
    print("PASS: archived Copter update 962 hits; host reproduced all 8 temperature rows.")
