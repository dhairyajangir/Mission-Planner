"""Join the pinned setup source references to two archived Copter parameter lists."""
import argparse
import csv
import hashlib
import io
import json
import runpy
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MAP = ROOT / "coverage/config-page-params.csv"
DECLARATIONS = ROOT / "coverage/ardupilot-param-names.csv"
BACKUP = ROOT / "sitl-evidence/custom-gcs-functions/params-baseline.param"
WIRE = ROOT / "sitl-evidence/archive-param-repeat-loss/to_client_output.bin"
COMBO = ROOT / "copter-setup-combo-availability/results.json"


def inspect():
    wire = runpy.run_path(str(ROOT / "copter-parameter-compare-wire/replay.py"))
    current, _, _ = wire["wire_values"]()
    names = set(current)
    assert names == set(wire["params"].loads(BACKUP.read_text())) and len(names) == 1431
    with MAP.open(encoding="utf-8", newline="") as f:
        refs = list(csv.DictReader(f))
    literal = [r for r in refs if r["declared_in_snapshot"] != "partial"]
    unique = {r["name"] for r in literal}
    declared = {r["name"] for r in literal if r["declared_in_snapshot"] == "yes"}
    with DECLARATIONS.open(encoding="utf-8", newline="") as f:
        copter_names = {r["name"] for r in csv.DictReader(f) if r["ArduCopter"] == "1"}
    declared_absent = declared - names
    groups = defaultdict(list)
    for r in refs:
        if r["kind"] == "setup-alias":
            groups[(r["page"], r["control"], int(r["line"]))].append(r)

    stream = io.StringIO(newline="")
    out = csv.writer(stream, lineterminator="\n")
    out.writerow(["page", "control", "source_line", "present_literal", "absent_literal", "dynamic_fragment", "result"])
    outcomes = Counter()
    for (page, control, line), entries in sorted(groups.items()):
        dynamic = [r["name"] for r in entries if r["declared_in_snapshot"] == "partial"]
        exact = [r["name"] for r in entries if r["declared_in_snapshot"] != "partial"]
        present = [n for n in exact if n in names]
        absent = [n for n in exact if n not in names]
        if dynamic:
            result = "dynamic"
        elif not present:
            result = "none"
        elif absent:
            result = "some"
        else:
            result = "all"
        out.writerow([page, control, line, "|".join(present), "|".join(absent), "|".join(dynamic), result])
        outcomes[result] += 1

    pin = next(r for r in literal if r["page"] == "ConfigHWAirspeed" and r["name"] == "ARSPD_PIN")
    assert pin["kind"] == "setup-alias" and pin["declared_in_snapshot"] == "yes" and pin["name"] not in names
    result_rows = json.loads(COMBO.read_text())["runtime"]["rows"]
    assert [(r["case"], r["parameter"], r["enabled"], r["key"], r["write_events"]) for r in result_rows] == [
        ("fresh_present", "ARSPD_PIN", "True", "15", "0"),
        ("fresh_absent", "ARSPD_PIN", "False", "0", "0"),
        ("rebound_absent", "ARSPD_PIN", "True", "0", "0"),
    ]
    summary = dict(source_rows=len(refs), pages=len({r["page"] for r in refs}), literal_rows=len(literal),
                   unique_literal_names=len(unique), runtime_names=len(names), present=len(names & unique),
                   declared_but_absent=len(declared - names), absent_and_undeclared=len(unique - names - declared),
                   present_and_undeclared=len((unique & names) - declared), dynamic_rows=len(refs)-len(literal),
                   matched_setup_locations=len(groups), page_control_pairs=len({(p, c) for p, c, _ in groups}),
                   declared_absent_copter=len(declared_absent & copter_names),
                   declared_absent_only_other_vehicles=len(declared_absent - copter_names),
                   setup_outcomes=dict(outcomes),
                   inputs={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in (MAP, DECLARATIONS, WIRE, BACKUP, COMBO)})
    return summary, stream.getvalue()


def verify():
    summary, table = inspect()
    assert json.loads((HERE / "summary.json").read_text()) == summary
    assert (HERE / "setup-bindings.csv").read_text(encoding="utf8") == table
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    if parser.parse_args().record:
        summary, table = inspect()
        (HERE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8", newline="\n")
        (HERE / "setup-bindings.csv").write_text(table, encoding="utf8", newline="\n")
    print(json.dumps(verify(), indent=2))
