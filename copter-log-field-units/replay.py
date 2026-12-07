"""Compare GPS field units on the original Copter BIN and a copy lacking the GPS FMTU record."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOG = ROOT / "sitl-evidence/nonempty-log-probe/downloaded.bin"
PROBE = ROOT / "research-tools/CopterLogGraphProbe.cs"
RELEASE = ROOT / "mission-planner-portable"
ARCHIVE = ROOT / "mission-planner-portable.zip"
OBS = HERE / "observation.json"
FIELDS = ("GMS", "Alt")
KEYS = ("original", "without_gps_fmtu")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def text(raw):
    return raw.split(b"\0", 1)[0].decode("ascii")


def fixture():
    data = LOG.read_bytes()
    assert digest(data) == "80f2d22edb979b0e9fc219da3c2dbc3a0ff4b86a7d8611728276bc5732041d6d"
    formats, lengths = {}, {128: 89}
    units, multipliers, mappings, gps = {}, {}, {}, []
    count = {"FMTU": 0, "UNIT": 0, "MULT": 0, "GPS": 0}
    pos = 0
    while pos < len(data):
        assert data[pos:pos+2] == b"\xa3\x95"
        kind = data[pos+2]
        if kind == 128:
            number, size, name, fmt, columns = struct.unpack_from("<BB4s16s64s", data, pos+3)
            formats[text(name)] = (number, text(fmt), text(columns).split(","))
            lengths[number] = size
        end = pos + lengths[kind]
        if end > len(data):
            assert kind == formats["MAG"][0] and end - len(data) == 4
            break  # Both inputs retain these final 31 bytes of an unrelated MAG record.
        for name in count:
            if name not in formats or kind != formats[name][0]:
                continue
            count[name] += 1
            if name == "GPS":
                assert formats[name][1] == "QBBIHBcLLeffffB"
                row = struct.unpack_from("<QBBIHBhiiiffffB", data, pos+3)
                assert row[1] == 0
                gps.append((row[3], row[9] / 100))
            elif name == "FMTU":
                _, target, uids, mids = struct.unpack_from("<QB16s16s", data, pos+3)
                mappings.setdefault(target, []).append((pos, end, text(uids), text(mids)))
            elif name == "UNIT":
                _, uid, label = struct.unpack_from("<QB64s", data, pos+3)
                units[chr(uid)] = text(label)
            elif name == "MULT":
                _, mid, value = struct.unpack_from("<QBd", data, pos+3)
                multipliers[chr(mid)] = value
        pos = end
    (start, end, uids, mids), = mappings[formats["GPS"][0]]
    mapping = {key: [uids[i], mids[i]] for i, key in enumerate(formats["GPS"][2]) if key in FIELDS}
    assert len(gps) == 391
    counterpart = data[:start] + data[end:]
    return gps, counterpart, dict(original_sha256=digest(data), counterpart_sha256=digest(counterpart),
        removed_offset=start, removed_bytes=end-start, counts=count, distinct_fmtu_types=len(mappings), fields={
            k: dict(unit_id=u, multiplier_id=m, unit=units[u], multiplier=multipliers[m])
            for k, (u, m) in mapping.items()})


def point_summary(values):
    return dict(count=len(values), first=values[0], last=values[-1],
                y_f64le_sha256=digest(b"".join(struct.pack("<d", v) for v in values)))


def capture():
    _, counterpart, meta = fixture()
    source = PROBE.read_text()
    # Reuse the established offscreen LogBrowse setup. Keep one line-index curve per process.
    old = 'string[] headers = {"x_time","x_line"};'
    assert old in source and 'for (int run = 0; run < 2; run++)' in source
    source = source.replace(old, '''string[] headers = {"x_time","x_line"};
            var unit = (Tuple<string, double>)buffer.GetType().GetMethod("GetUnit")
                .Invoke(buffer, new object[] {"GPS", args[4]});
            Console.WriteLine("UNIT\\t{0}\\t{1:R}", unit.Item1 ?? "<null>", unit.Item2);
            foreach (string name in new[] {"FMTU", "Unit", "Mult"})
            {
                var dictionary = (System.Collections.IDictionary)buffer.GetType()
                    .GetProperty(name).GetValue(buffer, null);
                Console.WriteLine("DICT\\t{0}\\t{1}", name, dictionary.Count);
            }''')
    source = source.replace("for (int run = 0; run < 2; run++)", "for (int run = 1; run < 2; run++)")
    old = 'new object[] {"Alt", "GPS", df, modifier, true, "0", ""}'
    assert source.count(old) == 1
    source = source.replace(old, 'new object[] {args[4], "GPS", df, modifier, true, "", ""}')
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    result = {"fixture": meta, "release": {}, "curves": {}, "dictionaries": {}}
    with zipfile.ZipFile(ARCHIVE) as archive:
        for name in ("MissionPlanner.exe", "MissionPlanner.Utilities.dll", "MissionPlanner.exe.config",
                     "GMap.NET.Core.dll", "ZedGraph.dll"):
            raw = (RELEASE / name).read_bytes()
            assert archive.read(name) == raw
            result["release"][name] = digest(raw)
    with tempfile.TemporaryDirectory(prefix="mp-log-units-") as workspace:
        temp = Path(workspace)
        cs, exe = temp / "Units.cs", temp / "Units.exe"
        cs.write_text(source, encoding="utf-8")
        subprocess.run([compiler, "/nologo", "/r:System.Windows.Forms.dll", "/r:Microsoft.CSharp.dll",
                        "/out:" + str(exe), cs], cwd=temp, check=True)
        shutil.copyfile(RELEASE / "MissionPlanner.exe.config", str(exe) + ".config")
        stripped = temp / "without-gps-fmtu.bin"
        stripped.write_bytes(counterpart)
        for case, file in zip(KEYS, (LOG, stripped)):
            curves = result["curves"][case] = {}
            for field in FIELDS:
                raw = temp / "points.csv"
                run = subprocess.run([exe, RELEASE, file, raw, temp, field], cwd=temp,
                                     text=True, capture_output=True, check=True, timeout=120)
                lines = run.stdout.splitlines()
                unit_line, = [l for l in lines if l.startswith("UNIT\t")]
                _, unit, mult = unit_line.split("\t")
                legend, = [l.split("x_line ", 1)[1].rsplit(" points=", 1)[0]
                           for l in lines if l.startswith("x_line ")]
                with raw.open(newline="") as handle:
                    values = [float(row["y"]) for row in csv.DictReader(handle)]
                dictionaries = {name: int(number) for line in lines if line.startswith("DICT\t")
                                for _, name, number in [line.split("\t")]}
                assert result["dictionaries"].setdefault(case, dictionaries) == dictionaries
                curves[field] = dict(unit=None if unit == "<null>" else unit, multiplier=float(mult),
                                     legend=legend, **point_summary(values))
    return result


def verify(data=None):
    data = data if data is not None else json.loads(OBS.read_text())
    gps, _, meta = fixture()
    assert meta == data["fixture"] and meta["fields"]["Alt"]["unit"] == "m"
    assert meta["fields"]["GMS"]["unit"] == "s"
    with zipfile.ZipFile(ARCHIVE) as archive:
        for name, sha in data["release"].items():
            assert digest(archive.read(name)) == sha
    for case in KEYS:
        dictionaries = data["dictionaries"][case]
        assert dictionaries == dict(FMTU=meta["distinct_fmtu_types"] - int(case == KEYS[1]), Unit=0, Mult=0)
        for i, field in enumerate(FIELDS):
            curve = data["curves"][case][field]
            unit = None if case == "original" else ""
            mult = 0 if case == "original" and field == "GMS" else 1
            assert (curve["unit"], curve["multiplier"]) == (unit, mult)
            assert curve["legend"] == f"GPS.{field}"
            expected = point_summary([point[i] for point in gps])
            assert all(curve[k] == v for k, v in expected.items()), (case, field, expected, curve)
    return data["curves"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--capture", action="store_true")
    modes.add_argument("--replay", action="store_true")
    opts = parser.parse_args()
    if opts.capture or opts.replay:
        result = capture()
        verify(result)
        if opts.capture:
            OBS.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        else:
            assert result == json.loads(OBS.read_text())
    print(json.dumps(verify(), indent=2))
