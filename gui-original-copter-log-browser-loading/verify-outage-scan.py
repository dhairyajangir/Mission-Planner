"""Compare two retained stock Log Browser sessions that opened the same outage log."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile

HERE = Path(__file__).resolve().parent
COMPLETED = HERE.parent / "copter-stock-gps-outage-review/outage"
EARLY_SESSION = "logbrowse-px1nqk8k"
LATER_SESSION = "logbrowse-w49g8gup"
DIGEST = "94ac496fc55b635c76066af29a3c94a748f2a401a96c3aa4830dc87f4c405536"


def verify():
    archive = HERE / "outage-scan-sources.tar.gz"
    assert sha256(archive.read_bytes()).hexdigest() == "ac4116316e640f41ab3cb6ca52131771d979f01d1ef61f96ef78bec5a1c810e7"
    with tarfile.open(archive) as evidence:
        def read(session, filename):
            return evidence.extractfile(f"{session}/{filename}").read().decode("utf-8", "replace")

        launch = read(EARLY_SESSION, "capture.sh")
        assert launch == read(LATER_SESSION, "capture.sh")
        assert "mono MissionPlanner.exe >/evidence/release.log" in launch
        earlier = read(EARLY_SESSION, "observation.log")
        later = (COMPLETED / "observation.log").read_text()
        for transcript in (earlier, later):
            assert f"{DIGEST}  /evidence/downloaded.bin" in transcript
        for manifest in (read(EARLY_SESSION, "archive-comparison.json"),
                         (COMPLETED / "archive-comparison.json").read_text()):
            release = json.loads(manifest)
            assert release["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
            assert release["release_files"] == release["matching"] == 1317
            assert release["missing"] == release["changed"] == []
        actions = re.findall(r"^(\S+Z) \d+ (\w+) \d+ \d+ (\S+)$", earlier, re.M)
        start = next(i for i, (_, action, label) in enumerate(actions) if (action, label) == ("click", "open"))
        actions = actions[start:]
        assert [(a, label) for _, a, label in actions[1:]] == [
            *(("observe", f"parsed-{i}") for i in range(10)), ("done", "finish")]
        times = [datetime.fromisoformat(t.replace("Z", "+00:00")) for t, _, _ in actions]
        assert (times[-2] - times[0]).total_seconds() == 70
        assert (times[-1] - times[0]).total_seconds() == 79
        for _, _, label in actions[:-1]:
            assert '0x200568 "Scanning File"' in read(EARLY_SESSION, f"windows-{label}.txt")
        first_log = read(EARLY_SESSION, "release.log")
        assert "Loading - Scanning File" in first_log and "LogBrowse - before read" in first_log
        assert "LogBrowse - LoadLog Done" not in first_log and "DFLogBuffer-linecount:" not in first_log
        second_log = read(LATER_SESSION, "release.log")
        stages = ["DFLogBuffer-linecount: 87743 time(ms): 63894.935", "LogBrowse - LoadLog Done",
                  "Loading - Loading.Close()", "LogBrowse - GraphItem: GPS Status 0"]
        positions = [second_log.index(stage) for stage in stages]
        assert positions == sorted(positions)
    print("Earlier session: same scan window at Open and ten passive checks; last action sampled at +70 s.")
    print("Later session: same input, 87,743 scan entries in 63,894.935 ms; GPS Status graphed.")


if __name__ == "__main__":
    verify()
