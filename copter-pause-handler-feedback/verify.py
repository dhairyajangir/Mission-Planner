"""Compile one pinned source method against a local mode double and compare feedback."""
import csv
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
AP = HERE.parent / "ardupilot-source/ardupilot-master"


def pinned(relative, digest):
    data = (AP / relative).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Pinned source changed: {relative}")
    return data


def source_inputs(work):
    cpp = pinned("ArduCopter/GCS_MAVLink_Copter.cpp", "072b1a9634e30c2074692e2f3947bf1ad822634fdae74690eebf2bfa80e00f1a")
    lines = cpp.splitlines(keepends=True)
    method = b"".join(lines[814:835])
    assert method.startswith(b"MAV_RESULT GCS_MAVLINK_Copter::handle_command_pause_continue(") and method.endswith(b"}\n")
    assert b"return handle_command_pause_continue(packet);" in lines[484]
    (work / "handler.inc").write_bytes(method)
    dialect = ElementTree.fromstring(pinned("modules/mavlink/message_definitions/v1.0/common.xml", "492351648eabb5ec9f61064eacf57d4b256887a8ebec8a0bca57572b539ad26b"))
    cmd = dialect.find(".//enum[@name='MAV_CMD']/entry[@name='MAV_CMD_DO_PAUSE_CONTINUE']")
    assert cmd.get("value") == "193" and "Values not equal to 0 or 1 are invalid" in cmd.find("param[@index='1']").text
    assert dialect.find(".//message[@name='COMMAND_INT']/field[@name='param1']").get("type") == "float"
    definitions = []
    for enum, names in [("MAV_RESULT", ["ACCEPTED", "FAILED", "DENIED"]), ("MAV_SEVERITY", ["INFO"])]:
        entries = []
        for name in names:
            token = f"{enum}_{name}"
            value = int(dialect.find(f".//enum[@name='{enum}']/entry[@name='{token}']").get("value"))
            entries.append(f"{token} = {value}")
        definitions.append(f"enum {enum} {{ " + ", ".join(entries) + " };")
    (work / "dialect.inc").write_text("\n".join(definitions) + "\n")


def compiler():
    explicit = os.environ.get("CXX")
    if explicit:
        return explicit
    if os.name == "nt":
        installed = sorted(Path("C:/tools/llvm-mingw").glob("*/bin/clang++.exe"))
        if installed:
            return str(installed[-1])
    return shutil.which("g++") or shutil.which("clang++")


def observe():
    cxx = compiler()
    if not cxx:
        raise RuntimeError("A local C++11 compiler is required")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        source_inputs(work)
        exe = work / ("probe.exe" if os.name == "nt" else "probe")
        flags = ["-static"] if os.name == "nt" else []
        subprocess.run([cxx, "-std=c++11", "-O0", *flags, "-I", str(work), str(HERE / "probe.cpp"), "-o", str(exe)], cwd=work, check=True, timeout=45)
        output = subprocess.check_output([str(exe)], text=True, timeout=10)
    rows = list(csv.reader(output.splitlines()))
    assert rows[1:] == [
        ["pause_accepted", "0", "0", "1", "0", "0", "-1", ""],
        ["pause_declined", "0", "4", "1", "0", "1", "6", "Failed to pause"],
        ["resume_accepted", "1", "0", "0", "1", "0", "-1", ""],
        ["resume_declined", "1", "4", "0", "1", "1", "6", "Failed to resume"],
        ["unsupported_integer", "2", "2", "0", "0", "0", "-1", ""],
    ]
    return output


if __name__ == "__main__":
    if sys.flags.optimize:
        raise ValueError("Keep assertions enabled")
    result = observe()
    frozen = HERE / "observations.csv"
    if sys.argv[1:] == ["--capture"]:
        with frozen.open("x", encoding="utf-8", newline="\n") as f:
            f.write(result)
    assert result == frozen.read_text(encoding="utf-8")
    print(result, end="")
