"""List the installed guest paths relevant to stock Mono profiling and reporting."""
import json
from pathlib import Path

ROOT = Path("/tmp/mission-planner-original-gui-nov21/root")
HERE = Path(__file__).resolve().parent
assert (ROOT/"usr/bin/mono").exists()
names = ("mprof-report", "mono", "mono-sgen", "perf", "gdb", "mono-profiler")
matches = set()
for folder in ("usr/bin", "usr/lib", "lib", "usr/local"):
    directory=ROOT/folder
    if directory.is_dir():
        for item in directory.rglob("*"):
            if (item.is_file() or item.is_symlink()) and ("profiler" in item.name.lower() or item.name in names):
                matches.add(str(item.relative_to(ROOT)))
(HERE/"profiler-inventory.json").write_text(json.dumps(sorted(matches),indent=2)+"\n")
print(sorted(matches))
