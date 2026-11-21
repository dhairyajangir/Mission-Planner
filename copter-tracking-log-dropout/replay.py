"""Replay the project's tracking report with selected altitude records withheld."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CORPUS = ROOT / "sitl-evidence/aerial-library-evidence"
SOURCE = CORPUS / "copter-logged-flight-00000001.BIN.gz"
REFERENCE = CORPUS / "control-tracking.csv"
ANALYZER = ROOT / "research-tools/analyze-control-tracking.py"
SOURCE_HASH = "fa3fa5f65c2a532ad26f7e3a61615ccea1035eb572cd0d8815ea018b4469a715"
ANALYZER_HASH = "0e0a20b61bfa805a39df38a6c77025a63993f8e33afdf2ca0dabbab4bb35ed9e"
FMT, CTUN, ANG, BAT = 128, 0, 198, 89
FORMATS = {FMT: b"BBnNZ", CTUN: b"Qffffffffffff", ANG: b"Qfffffff", BAT: b"QBfffffcfBBB"}
ROLL = "roll: desired - actual (ANG)"
ALT = "altitude: desired - actual (CTUN DAlt - Alt)"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def project_records():
    compressed = SOURCE.read_bytes()
    check(hashlib.sha256(compressed).hexdigest() == SOURCE_HASH, "Copter log identity")
    check(hashlib.sha256(ANALYZER.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == ANALYZER_HASH,
          "Tracking analyzer identity")
    data = gzip.decompress(compressed)
    lengths = {FMT: 89}
    headers, samples = {}, []
    offset = 0
    while offset < len(data):
        # The archived stream ends with only the first byte of another header.
        if offset == len(data) - 1 and data[offset] == 0xa3:
            break
        check(data[offset:offset + 2] == b"\xa3\x95", "Expected DataFlash header at %d" % offset)
        kind = data[offset + 2]
        end = offset + lengths[kind]
        check(end <= len(data), "Incomplete record")
        if kind == FMT:
            declared, size, name, fmt, _ = struct.unpack_from("<BB4s16s64s", data, offset + 3)
            lengths[declared] = size
            if declared in FORMATS:
                check(fmt.rstrip(b"\0") == FORMATS[declared], name)
                headers[declared] = data[offset:end]
        elif kind in FORMATS:
            samples.append(data[offset:end])
        offset = end
    return b"".join(headers[n] for n in FORMATS), samples


def timestamp(frame):
    return struct.unpack_from("<Q", frame, 3)[0]


def actual_height(frame):
    return struct.unpack_from("<f", frame, 31)[0]


def make_cases(samples):
    above = [timestamp(f) for f in samples if f[2] == CTUN and actual_height(f) > 1]
    low = [timestamp(f) for f in samples if f[2] == CTUN and actual_height(f) <= 1]
    check(above == sorted(above) and not any(above[0] < t < above[-1] for t in low),
          "Expected a single above-threshold interval in this archived log")
    interior = set(above[1:-1])
    sparse = [f for f in samples if f[2] != CTUN or timestamp(f) not in interior]
    return {"control": samples, "two_airborne_heights": sparse, "no_heights": [f for f in samples if f[2] != CTUN]}


def summarize(values):
    magnitudes = sorted(map(abs, values))
    n = len(values)
    return [n, round(math.fsum(magnitudes) / n, 4),
            round(math.sqrt(math.fsum(v * v for v in values) / n), 4),
            round(magnitudes[n * 95 // 100], 4), round(magnitudes[-1], 4)]


def expected(samples):
    above = [f for f in samples if f[2] == CTUN and actual_height(f) > 1]
    angles = [f for f in samples if f[2] == ANG]
    result = {"attitude_records_in_file": len(angles), "altitude_records_in_file": sum(f[2] == CTUN for f in samples),
              "battery_records_in_file": sum(f[2] == BAT for f in samples), "airborne_altitudes": len(above)}
    if above:
        first, last = timestamp(above[0]), timestamp(above[-1])
        selected = [f for f in angles if first <= timestamp(f) <= last]
        result["longest_gap_between_above_threshold_heights_s"] = max(
            timestamp(b) - timestamp(a) for a, b in zip(above, above[1:])) / 1e6
        result["roll"] = summarize([math.remainder(desired - actual, 360) for desired, actual in
                                    (struct.unpack_from("<ff", f, 11) for f in selected)])
        result["altitude"] = summarize([struct.unpack_from("<f", f, 27)[0] - actual_height(f) for f in above])
    return result


def numeric(row):
    return [int(row["n"]), *[float(row[k]) for k in ("mean_abs", "rms", "p95", "max")]]


def check_rows(name, rows, observed, reference):
    check(all(r["log"] == "copter-logged-flight" for r in rows), name)
    metrics = {r["metric"]: r for r in rows}
    battery, = [k for k in metrics if k.startswith("battery ")]
    check(metrics[battery] == reference[battery], "Battery control")
    if name == "no_heights":
        check(len(rows) == 1, "Unexpected airborne metrics without CTUN")
    else:
        check(len(rows) == 5 and numeric(metrics[ROLL]) == observed["roll"] and
              numeric(metrics[ALT]) == observed["altitude"], name)
        check(all(r == reference[k] for k, r in metrics.items() if k != ALT or name == "control"),
              "Difference from published tracking metrics")


def verify(fresh=False):
    header, samples = project_records()
    with REFERENCE.open(newline="") as f:
        reference = {r["metric"]: r for r in csv.DictReader(f) if r["log"] == "copter-logged-flight"}
    saved = {} if fresh else json.loads((HERE / "results.json").read_text())
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, frames in make_cases(samples).items():
            measured = expected(frames)
            if fresh:
                (folder / SOURCE.name).write_bytes(gzip.compress(header + b"".join(frames), mtime=0))
                out = folder / "report.csv"
                env = dict(os.environ, TMPDIR=tmp, TEMP=tmp, TMP=tmp, PYTHONDONTWRITEBYTECODE="1")
                subprocess.run([sys.executable, "-B", ANALYZER, folder, out, SOURCE.name], cwd=folder,
                               env=env, capture_output=True, check=True, timeout=180)
                rows = list(csv.DictReader(io.StringIO(out.read_text())))
            else:
                rows = saved[name]["reported_rows"]
            check_rows(name, rows, measured, reference)
            results[name] = {"input_summary": measured, "reported_rows": rows}
    if not fresh:
        check(results == saved, "Retained result differs")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    results = verify(fresh=args.record or args.replay)
    if args.record:
        (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    elif args.replay:
        check(results == verify(), "Fresh analyzer result differs")
    print({name: r["input_summary"] for name, r in results.items()})
