"""Build the original eight source/header files with host input, time and AP_Param shims."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LIB = ROOT / "ardupilot-source/ardupilot-master/libraries/AP_LeakDetector"


def verify_sources():
    records = {}
    for line in (HERE / "pinned-tree.txt").read_text().splitlines():
        mode, kind, expected, name = line.split()
        path = LIB / Path(name).name
        data = path.read_bytes().replace(b"\r\n", b"\n")
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert mode == "100644" and kind == "blob" and blob == expected, name
        records[path.name] = blob
    assert {p.name for p in LIB.iterdir()} == set(records) and len(records) == 8
    return records


def run(record):
    sources = verify_sources()
    compiler = shutil.which("g++")
    nm = shutil.which("nm")
    assert compiler and nm
    with tempfile.TemporaryDirectory(prefix="water-leak-component-") as tmp:
        build = Path(tmp)
        units = [LIB / name for name in sorted(sources) if name.endswith(".cpp")] + [HERE / "harness.cpp"]
        objects = []
        for unit in units:
            obj = build / (unit.stem + ".o")
            subprocess.run([compiler, "-std=c++11", "-O0", "-I", HERE / "include", "-I", LIB, "-c", unit, "-o", obj], check=True, timeout=60)
            objects.append(obj)
        exe = build / "leak-detector-probe"
        link_flags = ["-static", "-Wl,--no-insert-timestamp"] if os.name == "nt" else []
        subprocess.run([compiler, *link_flags, *objects, "-o", exe], check=True, timeout=60)
        content = subprocess.check_output([exe], text=True)
        symbols = []
        for obj in objects:
            lines = subprocess.check_output([nm, "-C", "--defined-only", obj], text=True).splitlines()
            symbols.extend(f"{obj.name}\t{line}" for line in lines if " T " in line)
        obj_symbols = "\n".join(symbols) + "\n"
        binary = exe.read_bytes()
        if record:
            (HERE / "observed.csv").write_text(content, encoding="ascii")
            (HERE / "defined-symbols.txt").write_text(obj_symbols, encoding="ascii")
            (HERE / "probe.bin.gz").write_bytes(gzip.compress(binary, mtime=0))
            result = {"toolchain": subprocess.check_output([compiler, "--version"], text=True).splitlines()[0],
                      "target": subprocess.check_output([compiler, "-dumpmachine"], text=True).strip(),
                      "pinned_commit": "72b238201f5ea3b556e3809b2ec704fcf701474a", "library_git_blobs": sources,
                      "exe_sha256": hashlib.sha256(binary).hexdigest(), "exit_code": 0}
            (HERE / "build.json").write_text(json.dumps(result, indent=2) + "\n")
        else:
            assert content == (HERE / "observed.csv").read_text()
        return content


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    print(run(parser.parse_args().record), end="")
