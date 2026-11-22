"""Replay the archived census count() using local, CRC-checked downlink records."""
import ast
from bisect import bisect_left
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "research-tools/sitl-mavlink-census.py"
ARCHIVE = ROOT / "gui-original-copter-led-readback/vehicle.tlog.gz"
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as dialect

EDGE = 1795325941126437  # timestamp of packet 95 preceding the observed gap
US = 1000000
DURATION = 5


def checked(value, expected):
    if value != expected:
        raise ValueError(f"Expected {expected!r}, got {value!r}")


def decode():
    raw = ARCHIVE.read_bytes()
    checked(hashlib.sha256(raw).hexdigest(), "44b6c23b448585be5ea67b9ee4c053e61867ec7132c8690330b0e89527354b96")
    data = gzip.decompress(raw)
    parser = dialect.MAVLink(None)
    events = []
    sources = Counter()
    heartbeats = Counter()
    last = None
    gap = {}
    i = 0
    while i < len(data):
        start = i + 8
        stamp = int.from_bytes(data[i:start], "big")
        version = data[start]
        if version not in (0xfd, 0xfe):
            raise ValueError(f"No frame at offset {start}")
        header = 10 if version == 0xfd else 6
        signature = 13 if version == 0xfd and data[start + 2] & 1 else 0
        end = start + header + data[start + 1] + 2 + signature
        if end > len(data):
            raise ValueError(f"Truncated frame at offset {start}")
        msg = parser.decode(bytearray(data[start:end]))
        if msg.get_msgId() not in dialect.mavlink_map:
            raise ValueError(f"Unknown message at offset {start}")
        key = (msg.get_srcSystem(), msg.get_srcComponent())
        sources[key] += 1
        if key == (1, 1):
            if msg.get_type() == "HEARTBEAT":
                heartbeats[(msg.type, bool(msg.base_mode & 128))] += 1
            if last:
                delta = stamp - last[0]
                if delta < 0:
                    raise ValueError("Non-monotonic recorded downlink clock")
                if delta > gap.get("elapsed_us", -1):
                    gap = {"elapsed_us": delta, "from_us": last[0], "to_us": stamp,
                           "sequence": [last[1], msg.get_seq()]}
            last = (stamp, msg.get_seq())
            if EDGE - 20 * US <= stamp <= EDGE + 20 * US:
                events.append((stamp, msg))
        i = end
    checked(set(sources), {(1, 1), (255, 190)})
    checked(heartbeats, {(2, False): 1215})
    checked(gap, {"elapsed_us": 5236849, "from_us": EDGE, "to_us": EDGE + 5236849, "sequence": [95, 96]})
    att = [(ts, msg.time_boot_ms) for ts, msg in events if msg.get_type() == "ATTITUDE"]
    before = max(x for x in att if x[0] <= EDGE)
    after = min(x for x in att if x[0] > EDGE)
    gap["bounding_attitude"] = {"file_us": [before[0], after[0]], "vehicle_ms": [before[1], after[1]]}
    checked([after[0] - before[0], after[1] - before[1]], [5381967, 250])
    return events, gap, dict((f"{s}/{c}", n) for (s, c), n in sources.items())


class FileReceiver:
    def __init__(self, events, start):
        self.start = self.now = start
        self.events = events
        self.index = bisect_left([t for t, _ in events], start)
        self.timeouts = 0

    def time(self):
        return (self.now - self.start) / US

    def recv_match(self, blocking, timeout):
        checked((blocking, timeout), (True, 1))
        deadline = self.now + US
        if self.index < len(self.events):
            stamp, msg = self.events[self.index]
            if stamp <= deadline:
                self.now = max(self.now, stamp)
                self.index += 1
                return msg
        self.now = deadline
        self.timeouts += 1
        return None


def original_count():
    source = SOURCE.read_bytes().replace(b"\r\n", b"\n")
    checked(hashlib.sha256(source).hexdigest(), "bb7b9f4eb876092b863edc7124ed2e8aac7326d8860946ca1e0c72efa0a1330b")
    tree = ast.parse(source)
    fn, = (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "count")
    text = ast.get_source_segment(source.decode(), fn)
    # Compile only the passive function. No collector setup, launches, or imports.
    namespace = {"Counter": Counter}
    exec(compile(text, str(SOURCE), "exec"), namespace)
    return namespace["count"]


def window(count, events, start):
    receiver = FileReceiver(events, start)
    count.__globals__["time"] = receiver
    result, seconds = count(receiver, DURATION)
    checked(seconds, DURATION)
    ref = Counter((m.get_type(), m.get_srcComponent()) for ts, m in events
                  if start <= ts <= receiver.now)
    checked(result, ref)
    return {"start_us": start, "nominal_s": seconds, "elapsed_us": receiver.now - start,
            "recv_timeouts": receiver.timeouts, "packets": sum(result.values()),
            "by_type_component": {f"{t}/{c}": n for (t, c), n in sorted(result.items())}}


def replay():
    events, gap, sources = decode()
    count = original_count()
    edge = EDGE + 1
    windows = {name: window(count, events, edge + offset * US)
               for name, offset in [("before_gap", -5), ("inside_gap", 0), ("after_gap", 5)]}
    checked(windows["inside_gap"]["recv_timeouts"], 5)
    checked(windows["inside_gap"]["packets"], 0)
    start = edge - 15 * US
    end = start + DURATION * US
    retained = [(ts, msg) for ts, msg in events if not start <= ts < end]
    missing = len(events) - len(retained)
    windows["matched_complete"] = window(count, events, start)
    windows["matched_withheld"] = window(count, retained, start)
    windows["next_complete"] = window(count, events, end)
    windows["next_received"] = window(count, retained, end)
    checked(windows["next_received"], windows["next_complete"])
    checked(windows["matched_withheld"]["packets"], 0)
    checked(windows["matched_withheld"]["recv_timeouts"], 5)
    assert missing > 0 and windows["before_gap"]["packets"] > 0 and windows["after_gap"]["packets"] > 0
    with (ROOT / "sitl-evidence/mavlink-census/mavlink-census.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["vehicle"] == "copter"]
    hb, = [r for r in rows if r["message"] == "HEARTBEAT"]
    checked((len(rows), hb["ground_count_60s"], hb["flight_count_30s"]), (7, "108", "70"))
    return {"file_source_counts": sources, "disarmed_quad_heartbeats": 1215,
            "observed_gap": gap, "deliberately_withheld_packets": missing, "windows": windows}


if __name__ == "__main__":
    result = replay()
    frozen = HERE / "results.json"
    if sys.argv[1:] == ["--capture"]:
        with frozen.open("x", encoding="utf-8") as f:
            f.write(json.dumps(result, indent=2) + "\n")
    checked(result, json.loads(frozen.read_text(encoding="utf-8")))
    for name, row in result["windows"].items():
        print(name, row["packets"], "packets,", row["recv_timeouts"], "timeouts,", row["elapsed_us"], "us")
    print("PASS", result["deliberately_withheld_packets"], "known records withheld in matched trial")
