"""Check observer notes and cached-mode transitions in four historical trial segments."""
import csv
from decimal import Decimal as D
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sitl-evidence/copter-crash-and-modes-flip"
EXPECTED = {
    "althold-centred": ("68.734", "69.872", "69.892", 58, 1.14),
    "althold-centred-repeat": ("84.818", "85.942", "85.961", 57, 1.12),
    "althold-abandon-by-stick": ("383.776", "384.257", "384.276", 25, 0.48),
}


def check():
    documents = {
        DATA / "flip-notes.txt": "772c43e08a620cfbc40cceb3c9ba343f824d1e151de97efbedb6150d1327cdd7",
        DATA / "flip-track.csv": "c281193b5f5e7bf0c0b0929f14d202bdd4adb7dc80a51aa9181a84fdd657440e",
        DATA / "flip-summary.json": "b5985ee9130470a4521cda67d191ad5585a00d71ff4db481fd8ab14a060d7b28",
        ROOT / "research-tools/sitl-copter-flip-mode.py": "1fbb08640c97cde7028f9be920db5163da3b627ea56ecdcf1cf7d8c03296d291",
        ROOT / "ardupilot-source/ardupilot-master/ArduCopter/mode_flip.cpp": "f8a127387af5577f6805bd1e586926294fa1bf4c73d6c2adf64e12094ccf478c",
    }
    for path, digest in documents.items():
        assert sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest, path.name
    notes = (DATA / "flip-notes.txt").read_text().splitlines()
    data = {r["case"]: r for r in json.loads((DATA / "flip-summary.json").read_text())}
    with (DATA / "flip-track.csv").open() as f:
        rows = list(csv.DictReader(f))
    refused = "althold-high-roll-stick"
    monitored = {}
    for case in [*EXPECTED, refused]:
        begin, = [i for i, line in enumerate(notes) if f"{case}: from " in line]
        end = next(i for i in range(begin + 1, len(notes)) if " RESULT " in notes[i])
        retained = notes[begin:end]
        inputs = re.search(r"roll=(\d+) pitch=(\d+) \(RC_CHANNELS seen \((\d+), (\d+), (\d+), (\d+)\)\)", retained[0])
        assert inputs and inputs.groups()[:2] == inputs.groups()[2:4]
        monitored[case] = inputs.groups()[2:]
        summary = data[case]
        if case == refused:
            assert "from ALT_HOLD" in retained[0]
            assert retained[1:] == ["t= 264.4 vehicle: Mode change to Flip failed: init failed"]
            samples = [r for r in rows if r["case"] == case]
            assert [r["mode"] for r in samples] == ["REQUEST"] + ["ALT_HOLD"] * 350
            assert summary["flip_mode_seen"] is False and summary["flip_active_s"] is None
            assert summary["mode_after"] == "ALT_HOLD" and summary["armed_end"] is True
            print("Rejected entry: vehicle initialization failure, 350 ALT_HOLD rows, no FLIP observed")
            continue
        first, last, returned, n, duration = EXPECTED[case]
        assert not any(" vehicle:" in line for line in retained)
        transitions = [m.groups() for line in retained if (m := re.match(r"t=\s*(\d+\.\d) mode=(\w+) armed=(\w+)$", line))]
        assert [(m, a) for _, m, a in transitions] == [("FLIP", "True"), ("ALT_HOLD", "True")]
        diagnostic = [line for line in retained if line.endswith("(abandon)")]
        if case.endswith("by-stick"):
            assert len(diagnostic) == 1
            i = retained.index(diagnostic[0])
            assert retained[i-1].endswith("mode=FLIP armed=True") and retained[i+1].endswith("mode=ALT_HOLD armed=True")
            assert diagnostic[0].split()[1] == transitions[-1][0] == "384.3"
        else:
            assert not diagnostic
        states = [(mode, list(g)) for mode, g in groupby((r for r in rows if r["case"] == case), key=lambda x: x["mode"])]
        assert [s for s, _ in states] == ["REQUEST", "FLIP", "ALT_HOLD"]
        active, following = states[1][1], states[2][1]
        assert (active[0]["seconds"], active[-1]["seconds"], following[0]["seconds"], len(active)) == (first, last, returned, n)
        assert abs(D(transitions[0][0]) - D(first)) < D(".1") and abs(D(transitions[1][0]) - D(returned)) < D(".1")
        assert summary["flip_mode_seen"] is True
        assert summary["mode_after"] == "ALT_HOLD" and summary["armed_end"] and summary["flip_active_s"] == duration
        print(case, "last active-mode row:", last, "first returning-mode row:", returned, "reported seconds:", duration)
    ordinary = monitored["althold-centred"]
    assert ordinary == monitored["althold-centred-repeat"] and len(set(ordinary)) == 1
    assert int(monitored[refused][0]) > int(ordinary[0]) and monitored[refused][1:] == ordinary[1:]


if __name__ == "__main__":
    if sys.flags.optimize:
        raise ValueError("Keep assertions enabled")
    check()
