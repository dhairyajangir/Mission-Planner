"""Run the project's Python 3 adaptation against the stock Auto Analysis input."""
import argparse
import hashlib
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "mission-planner-1.3.83-source/LogAnalyzer/py2exe"
LOG = ROOT / "sitl-evidence/nonempty-log-probe/converted.log"
INPUT_HASH = "2a09825386071ec0a636c61edbf6296d10e189fe440835ef253c21063b1d7576"


def replay(output):
    if hashlib.sha256(LOG.read_bytes()).hexdigest() != INPUT_HASH:
        raise ValueError("Unexpected Copter input")
    output.mkdir(exist_ok=False, parents=True)
    with tempfile.TemporaryDirectory(prefix="copter-report-") as path:
        scratch = Path(path)
        scripts = scratch / "analyzer"
        shutil.copytree(SOURCE, scripts)
        for name, old, new in (
            ("LogAnalyzer.py", b"except Exception, e:", b"except Exception as e:"),
            ("DataflashLog.py", b".iteritems()", b".items()"),
            ("tests/TestParams.py", b".iteritems()", b".items()"),
            ("tests/TestPitchRollCoupling.py", b".iteritems()", b".items()"),
        ):
            file = scripts / name
            content = file.read_bytes()
            if content.count(old) != 1:
                raise ValueError(f"Unexpected adaptation site in {name}")
            file.write_bytes(content.replace(old, new))
        shutil.copyfile(ROOT / "research-tools/imp_shim.py", scripts / "imp.py")
        shutil.copyfile(LOG, scratch / "copter.log")
        result = subprocess.run(
            [sys.executable, "-B", str(scripts / "LogAnalyzer.py"), "-s", "-x", "report.xml", "copter.log"],
            cwd=scratch, capture_output=True, timeout=240,
        )
        for name, stream in (("stdout.txt", result.stdout), ("stderr.txt", result.stderr)):
            (output / name).write_bytes(stream)
        result.check_returncode()
        shutil.copyfile(scratch / "report.xml", output / "report.xml")
    (output / "runtime.txt").write_text(
        f"{platform.python_implementation()} {platform.python_version()}\nNumPy {numpy.__version__}\n"
        f"{platform.system()} {platform.machine()}\nInput SHA-256 {INPUT_HASH}\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New output directory")
    replay(parser.parse_args().output.resolve())
