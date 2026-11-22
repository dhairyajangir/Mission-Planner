"""Extract original executable event subscriptions and window construction using Mono.Cecil."""
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
inspect = runpy.run_path(str(HERE.parent / "gui-original-copter-osd/read_registration.py"))["inspect"]
inspect.__globals__["HERE"] = HERE

if __name__ == "__main__":
    (HERE/"registration.txt").write_text(inspect(),encoding="utf-8")
