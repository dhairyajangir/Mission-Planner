"""Rebuild the pinned file loader and compare its host outputs with the archived breakpoint."""
import csv
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "ardupilot-source/ardupilot-master/libraries"
SWEEP = ROOT / "sitl-evidence/aerial-gdb-library-sweep-all-functions"
PIN = "72b238201f5ea3b556e3809b2ec704fcf701474a"
HASHES = {
    "AP_JSON.cpp": "fd248bf2f9b41f28a504896ade03abe49cb788352212647813cfd4e3adb9993d",
    "AP_JSON.h": "b6556ce1294e840f2ae820fb1b22b81ac2de4fa14cdf2a94d462901799b51c48",
}
EXPECTED = ["present: theme=blue", "No such json file settings.json",
            "missing: nullptr", "restored: theme=blue"]


def check_archive():
    provenance = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_bytes())
    assert provenance["git_tree_response_sha"] == PIN and provenance["mismatches"] == []
    for filename, expected in HASHES.items():
        assert hashlib.sha256((SOURCE / "AP_JSON" / filename).read_bytes()).hexdigest() == expected
    transcript = (SWEEP / "copter-gdb.txt").read_text()
    assert "Starting sketch 'ArduCopter'" in transcript
    with (SWEEP / "copter-hits.csv").open(newline="") as stream:
        counts = {row["function"]: int(row["hits"]) for row in csv.DictReader(stream)}
    for number, function in ((6, "load_json"), (7, "parse")):
        symbol = "AP_JSON::" + function
        assert counts[symbol] == 1
        assert re.search(rf"^{number}\s+breakpoint .*<{symbol}\([^\n]+\n\s*breakpoint already hit 1 time", transcript, re.M)


def allocator_source():
    # Retain the archived zero-filled allocation bodies and supply host C++ signatures.
    original = (SOURCE / "AP_Common/c++.cpp").read_text()
    snippets = ["#include <cstdlib>", "#include <new>"]
    for name in ("new", "new[]"):
        start = original.index(f"void * operator {name}(size_t size, std::nothrow_t const &nothrow)")
        body = original[original.index("{", start):original.index("\n}", start) + 2]
        assert "return(calloc(size, 1));" in body
        snippets.append(f"void *operator {name}(size_t size, const std::nothrow_t &) noexcept\n" + body)
    # Default throwing new in the host runtime remains in use for std::string/map.
    return "\n".join(snippets)


def main():
    check_archive()
    compiler = os.environ.get("CXX")
    if os.name == "nt":
        # Surface missing compiler/runtime dependencies as process errors in unattended use.
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
        if not compiler:
            installed = sorted(Path("C:/tools/llvm-mingw").glob("*/bin/clang++.exe"))
            if installed:
                compiler = str(installed[-1])
    compiler = compiler or "g++"
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        (work / "allocator.cpp").write_text(allocator_source())
        fixture = b'{"theme":"blue"}\n'
        (work / "settings.json").write_bytes(fixture)
        program = work / ("probe.exe" if os.name == "nt" else "probe")
        inputs = [SOURCE / "AP_JSON/AP_JSON.cpp", HERE / "probe.cpp", work / "allocator.cpp"]
        flags = ["-static"] if os.name == "nt" else []
        subprocess.run([compiler, "-std=gnu++11", *flags, "-I", HERE / "host", "-I", SOURCE / "AP_JSON",
                        *inputs, "-o", program], check=True, cwd=work, timeout=90)
        result = subprocess.run([program], cwd=work, text=True, capture_output=True, check=True, timeout=10)
        assert result.stdout.splitlines() == EXPECTED, result.stdout
        assert (work / "settings.json").read_bytes() == fixture
        print(result.stdout, end="")
        print("Original Copter GDB: load_json=1 hit, parse=1 hit")


if __name__ == "__main__":
    main()
