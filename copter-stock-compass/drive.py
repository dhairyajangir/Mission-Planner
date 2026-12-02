from pathlib import Path
import re
import subprocess
import sys
import time

guest=Path(sys.argv[1])
step=int(sys.argv[2])
command=sys.argv[3]
parts=command.split()
label=parts[-1]
assert guest.parent == Path("/tmp/mp-codex-compass")
assert re.fullmatch(r"[a-z0-9-]+",label)
if step:
    action=guest / f"action-{step}"
    with action.open("x") as f:
        print(command,file=f)
if command=="done":
    raise SystemExit(0)
if command=="snap - failed":
    (guest/"report-failure").touch(exist_ok=False)
raw=guest/f"screen-{label}.xwd"
for _ in range(240):
    if raw.is_file() and raw.stat().st_size>=4096000: break
    time.sleep(0.5)
else:
    raise SystemExit(f"Capture did not arrive: {label}")
subprocess.run(["convert",raw,Path(__file__).resolve().parent/(label+".png")],check=True)
