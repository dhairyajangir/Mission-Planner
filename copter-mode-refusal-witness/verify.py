"""Read archived mode notifications and the historical collector. Never execute the collector."""
import ast
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "sitl-evidence"
REFUSAL = "Mode change to Turtle failed: init failed"
DIRECTORIES = ("copter-turtle-entry", "copter-turtle-entry-recheck", "copter-turtle-entry-recheck-s1")


def collector():
    source = (ROOT / "research-tools/sitl-copter-turtle-entry.py").read_text()
    tree = ast.parse(source)
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    loop, = [n for n in ast.walk(main) if isinstance(n, ast.For) and ast.unparse(n.target) == "(step, action)"]
    cases = ast.literal_eval(loop.iter)
    denied, control = cases[2:]
    assert "stopped" in denied[0] and denied[1] != control[1]
    branch, = [n for n in ast.walk(loop) if isinstance(n, ast.If) and
               ast.unparse(n.test) == f"action == {denied[1]!r}"]
    statements = [ast.unparse(n) for n in branch.body]
    assert statements.index("L.rc = False") < statements.index("L.pump(5.0)")
    assert "let the override time out" in ast.get_source_segment(source, loop)
    assert [ast.unparse(n) for n in loop.body].index("r = L.try_turtle()") > 0
    link, = [n for n in tree.body if isinstance(n, ast.ClassDef) and any(
        isinstance(m, ast.FunctionDef) and m.name == "try_turtle" for m in n.body)]
    methods = {m.name: ast.unparse(m) for m in link.body if isinstance(m, ast.FunctionDef)}
    assert "if self.rc:" in methods["pump"] and "self.hb = msg" in methods["pump"]
    assert "'HEARTBEAT'" in methods["pump"] and "'STATUSTEXT'" in methods["pump"]
    assert "type='COMMAND_ACK'" in methods["try_turtle"] and "self.texts.clear()" in methods["try_turtle"]
    assert "self.hb.custom_mode" in methods["try_turtle"] and "self.hb =" not in methods["try_turtle"]
    return [label for label, _ in cases]


def main():
    labels = collector()
    original = json.loads((EVIDENCE / "copter-untested-modes/modes-results.json").read_bytes())
    sweep, = [row for row in original["modes"] if row["mode"] == "TURTLE"]
    assert sweep["mode_before"] == sweep["mode_after"] == "STABILIZE"
    assert not sweep["accepted"] and not sweep["armed_after"] and sweep["texts"] == []
    assert "ack result 4" in sweep["answer"]
    assert "ModeTurtle::init" in original["hit"] and "ModeTurtle::run" in original["not_reached"]
    for name in DIRECTORIES:
        directory = EVIDENCE / name
        rows = json.loads((directory / "turtle-entry.json").read_bytes())
        assert [r["step"] for r in rows] == labels
        assert [(r["ack_result"], r["custom_mode"]) for r in rows] == [(4, 0), (4, 0), (4, 0), (0, 28)]
        assert all(r["statustext"] == REFUSAL for r in rows[:3])
        assert rows[3]["statustext"].startswith("Turtle:") and REFUSAL not in rows[3]["statustext"]
        with (directory / "turtle-entry.csv").open(newline="") as stream:
            text_rows = list(csv.DictReader(stream))
        assert text_rows == [{k: str(v) for k, v in row.items()} for row in rows]
        if name != DIRECTORIES[0]:
            lines = (directory / "stdout.txt").read_text().splitlines()
            assert [ast.literal_eval(line) for line in lines if line.startswith("{")] == rows
        print(f"{name}: withheld-input step ACK 4 / reported mode 0 / initialization refusal; "
              "comparison ACK 0 / reported mode 28")


if __name__ == "__main__":
    main()
