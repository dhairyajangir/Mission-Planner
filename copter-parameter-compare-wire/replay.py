"""Compare recorded Copter PARAM_VALUE messages with a separate retained backup."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
sys.path.insert(0, str(ROOT / "custom-gcs"))
from pymavlink.dialects.v20.ardupilotmega import MAVLink
from customgcs import params

WIRE = ROOT / "sitl-evidence/archive-param-repeat-loss/to_client_output.bin"
BACKUP = ROOT / "sitl-evidence/custom-gcs-functions/params-baseline.param"
TEMPLATE = ROOT / "copter-parameter-compare/CompareRows.cs"
ARCHIVE = ROOT / "mission-planner-portable.zip"
RELEASE = ROOT / "mission-planner-portable"
RECORD = HERE / "rows.json"
FILTERED = ["BARO1_GND_PRESS", "BARO2_GND_PRESS", "BARO3_GND_PRESS",
            "BARO_GND_TEMP", "FENCE_TOTAL", "FORMAT_VERSION"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def wire_values():
    data = WIRE.read_bytes()
    assert sha(data) == "32f28fa70496bc700bc23a08d8ac95bcee1d31e703e90d162ce103377eeba5e9"
    assert sha(BACKUP.read_bytes()) == "d21572f44b22b77646c067954e8f62d58dd8690915fccbc245a2e9ef5848395e"
    parser = MAVLink(None)
    current, indexed = {}, {}
    groups = Counter()
    i = 0
    while i < len(data):
        tag = data[i]
        if tag not in (0xFE, 0xFD):
            i += 1  # The serial trace also includes plain-text boot messages.
            continue
        size = data[i+1] + (8 if tag == 0xFE else 12)
        if tag == 0xFD and data[i+2] & 1:
            size += 13
        packet = data[i:i+size]
        assert len(packet) == size
        msg = parser.parse_char(packet)
        assert msg is not None
        i += size
        if msg.get_type() != "PARAM_VALUE":
            continue
        assert (msg.get_srcSystem(), msg.get_srcComponent()) == (1, 1)
        current[msg.param_id] = msg.param_value
        groups[(msg.param_count, msg.param_index == 65535)] += 1
        if msg.param_count == 1431 and msg.param_index < 1431:
            pair = (msg.param_id, msg.param_value)
            assert indexed.setdefault(msg.param_index, pair) == pair
    assert set(indexed) == set(range(1431))
    snapshot = dict(indexed.values())
    assert set(current) == set(snapshot) and len(current) == 1431
    updates = {name: [value, current[name]] for name, value in sorted(snapshot.items())
               if value != current[name]}
    assert set(updates) == {"BARO1_GND_PRESS", "BARO2_GND_PRESS", "MIS_TOTAL"}
    summary = [{"advertised_count": count, "index_65535": special, "frames": number}
               for (count, special), number in sorted(groups.items())]
    return current, summary, updates


def capture():
    current, _, _ = wire_values()
    source = TEMPLATE.read_text()
    old = "var current = candidate.ToDictionary(entry => entry.Key, entry => (double)(float)entry.Value);"
    new = """var current = new Dictionary<string, double>();
        foreach (var entry in File.ReadAllLines(args[2]))
        {
            var fields = entry.Split('\\t');
            uint bits = UInt32.Parse(fields[1], CultureInfo.InvariantCulture);
            current.Add(fields[0], (double)BitConverter.ToSingle(BitConverter.GetBytes(bits), 0));
        }
        foreach (var omitted in current.Keys.Except(candidate.Keys).OrderBy(key => key))
            Console.WriteLine("FILTERED\\t{0}", omitted);"""
    assert source.count(old) == 1
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory(prefix="mp-compare-wire-") as work:
        work = Path(work)
        cs = work / "CompareRows.cs"
        cs.write_text(source.replace(old, new), encoding="utf-8")
        values = work / "current.tsv"
        values.write_text("".join(f"{name}\t{struct.unpack('<I', struct.pack('<f', value))[0]}\n"
                                  for name, value in sorted(current.items())), encoding="ascii")
        exe = work / "CompareRows.exe"
        subprocess.run([compiler, "/nologo", "/out:" + str(exe), cs], cwd=work, check=True)
        run = subprocess.run([exe, RELEASE, BACKUP, values], cwd=work, check=True,
                             capture_output=True, text=True)
    rows, filtered, modules = [], [], {}
    with zipfile.ZipFile(ARCHIVE) as archive:
        for line in run.stdout.splitlines():
            kind, *cells = line.split("\t")
            if kind == "ROW":
                rows.append(cells)
            elif kind == "FILTERED":
                filtered.extend(cells)
            elif kind == "COUNT":
                counts = list(map(int, cells))
            elif kind == "MODULE":
                name, = cells
                blob = (RELEASE / name).read_bytes()
                assert archive.read(name) == blob
                modules[name] = sha(blob)
    return dict(rows=rows, counts=counts, filtered=sorted(filtered), modules=modules,
                fixtures={str(p.relative_to(ROOT).as_posix()): sha(p.read_bytes()) for p in (WIRE, BACKUP)})


def verify(record=None):
    record = record if record is not None else json.loads(RECORD.read_text())
    current, groups, updates = wire_values()
    saved = params.loads(BACKUP.read_text())
    assert set(saved) == set(current) and record["filtered"] == FILTERED
    assert record["fixtures"] == {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in (WIRE, BACKUP)}
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert {"MissionPlanner.exe", "MissionPlanner.Utilities.dll"} <= set(record["modules"])
        for name, digest in record["modules"].items():
            assert sha(archive.read(name)) == digest
    expected = {n for n in current if n not in FILTERED and format(current[n], ".15g") != format(saved[n], ".15g")}
    rows = record["rows"]
    assert {r[0] for r in rows} == expected and len(rows) == len(expected)
    assert record["counts"] == [1431, 1425, len(expected)]
    for name, old, new, selected in rows:
        assert selected == "True" and old != new
        assert params.same(float(old), current[name]) and params.same(float(new), saved[name])
    actual = {n for n, old, new, _ in rows if not params.same(float(old), float(new))}
    differences = params.diff(current, saved)
    assert actual == {d.name for d in differences} == {"STAT_RUNTIME"}
    return dict(counts=record["counts"], filtered=FILTERED, representation_only=len(rows)-len(actual),
                prototype_differences=[vars(d) for d in differences], wire_groups=groups,
                indexed_to_last_value=updates)


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    modes = options.add_mutually_exclusive_group()
    modes.add_argument("--capture", action="store_true")
    modes.add_argument("--replay", action="store_true")
    args = options.parse_args()
    if args.capture or args.replay:
        result = capture()
        verify(result)
        if args.capture:
            RECORD.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        else:
            assert result == json.loads(RECORD.read_text())
    print(json.dumps(verify(), indent=2))
