"""Build and exercise the original compressed ROMFS reader with a present and omitted member."""
import contextlib
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / "ardupilot-source/ardupilot-master"
LIBS = SRC / "libraries"
NAME = "default_params/copter.parm"
PARAM = SRC / "Tools/autotest" / NAME
PIN = "72b238201f5ea3b556e3809b2ec704fcf701474a"
HASHES = {
    "libraries/AP_ROMFS/AP_ROMFS.cpp": "da54f7efc571b30368138ea6e1bc9a313d5ad09e8369fde3c133cf019c5fbae9",
    "libraries/AP_ROMFS/AP_ROMFS.h": "d83ac6765c758bbbc347041dbe8a538a39adc6e268500b099eaa10df755d10d8",
    "libraries/AP_ROMFS/AP_ROMFS_config.h": "e632fd8081a30087e2c2db6af7b6e7babe72a3964fccbfa9e540962703a6ad0e",
    "libraries/AP_ROMFS/tinflate.cpp": "e03907b73d6ce5fedfb0c9841dfda2552bfbc08dbc80290b0e546ae699152fbc",
    "libraries/AP_ROMFS/tinf.h": "90ba78f9ac4e6c5271514824e21d0cd489a9d26d518fb72378c2866482bd24b9",
    "libraries/AP_Math/crc.cpp": "df18c069ee62dee9e5162c868b9c32e469ce112983ef69835a7116ce072b5bf7",
    "libraries/AP_Math/crc.h": "02d0e783a0a782951b0d3750dafe0b699c633a7b69f1289fc485c4e0365adbc5",
    "Tools/ardupilotwaf/embed.py": "dafa6a6aeb6c4f85b468d976024317ff32bfcca8c7ad90fa2d7e5816fab965e4",
    "Tools/autotest/default_params/copter.parm": "5e01345b45d1c6190b28bece5638bbdd4cf1cce35e05bbbf480ab24d2b51aa0e",
}


def verify_archive():
    manifest = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_bytes())
    assert manifest["git_tree_response_sha"] == PIN and not manifest["mismatches"]
    for name, digest in HASHES.items():
        assert hashlib.sha256((SRC / name).read_bytes()).hexdigest() == digest, name
    transcript = (ROOT / "sitl-evidence/aerial-gdb-hits/copter-gdb.txt").read_text()
    assert "Loaded defaults from @ROMFS/" + NAME in transcript
    assert "`AP_ROMFS`" in (ROOT / "ArduPilot-Aerial-Library-Execution-Trace.md").read_text(encoding="utf-8")
    assert "AP_ROMFS::find_decompress(fname, file[idx].size)" in (
        LIBS / "AP_Filesystem/AP_Filesystem_ROMFS.cpp").read_text()


def check_read(executable, work, name, expected):
    output = work / "readback.bin"
    if output.exists():
        output.unlink()
    run = subprocess.run([executable, name], cwd=work, capture_output=True, text=True, check=True, timeout=10)
    if expected is None:
        assert run.stdout.strip() == "found=0 stat_size=123456 data=null read_size=123456"
        assert not output.exists()
    else:
        size = len(expected)
        assert run.stdout.strip() == f"found=1 stat_size={size} data=present read_size={size}"
        assert output.read_bytes() == expected
    print(name, run.stdout.strip())


def main():
    verify_archive()
    compiler = os.getenv("CXX")
    if os.name == "nt":
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
        if not compiler:
            local = sorted(Path("C:/tools/llvm-mingw").glob("*/bin/clang++.exe"))
            compiler = str(local[-1]) if local else None
    embed = runpy.run_path(str(SRC / "Tools/ardupilotwaf/embed.py"))["create_embedded_h"]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for sub in ("AP_HAL", "AP_Common"):
            (work / sub).mkdir()
        (work / "AP_HAL/AP_HAL_Boards.h").write_text("#pragma once\n")
        (work / "AP_Common/AP_Common.h").write_text(
            "#pragma once\n#include <stdlib.h>\n#define ARRAY_SIZE(x) (sizeof(x)/sizeof(x[0]))\n"
            "#define __EXTFLASHFUNC__\n#define malloc(n) calloc(1,n)\n")
        # Fresh generated table for each build. The independent second member always remains.
        witness = work / "label.txt"
        witness.write_bytes(b"offline check\n")
        for variant in ("present", "omitted"):
            members = [("label.txt", str(witness))]
            if variant == "present":
                members.append((NAME, str(PARAM)))
            embed_log = io.StringIO()
            with contextlib.redirect_stdout(embed_log):
                ok = embed(str(work / "ap_romfs_embedded.h"), members, uncompressed=False)
            assert ok, embed_log.getvalue()
            exe = work / (variant + (".exe" if os.name == "nt" else ""))
            flags = ["-static"] if os.name == "nt" else []
            subprocess.run([compiler or "g++", "-std=c++11", *flags, "-DAP_ROMFS_ENABLED=1", "-I", work,
                            "-I", LIBS, "-I", LIBS / "AP_ROMFS", LIBS / "AP_ROMFS/AP_ROMFS.cpp",
                            LIBS / "AP_ROMFS/tinflate.cpp", LIBS / "AP_Math/crc.cpp", HERE / "probe.cpp",
                            "-o", exe], cwd=work, check=True, timeout=90)
            check_read(exe, work, NAME, PARAM.read_bytes() if variant == "present" else None)
            check_read(exe, work, "label.txt", witness.read_bytes())
        check_read(work / ("present.exe" if os.name == "nt" else "present"), work, NAME, PARAM.read_bytes())


if __name__ == "__main__":
    main()
