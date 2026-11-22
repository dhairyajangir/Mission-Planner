"""Losslessly convert selected original Xvfb frames and retain capture provenance."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SELECTED = [(26, "before.png", "18:07:36", 6), (34, "during.png", "18:07:53", 1),
            (40, "after.png", "18:08:06", 6)]


def save_png(source, target):
    data = subprocess.check_output(["convert", str(source), "-strip", "png:-"])
    target.write_bytes(data)
    def rgb(p):
        return subprocess.check_output(["convert", str(p), "-depth", "8", "rgb:-"])
    original = rgb(source)
    assert original == rgb(target)
    return hashlib.sha256(original).hexdigest()


def retain(scratch):
    obs = scratch / "obs"
    assert scratch.name == "stock-gps-status-playback-y9iv3f9h"
    records = []
    times = dict(row.split(",") for row in (obs / "times.csv").read_text().splitlines())
    for i, name, utc, fix in SELECTED:
        source = obs / "frames" / f"{i}.xwd"
        digest = save_png(source, HERE / name)
        records.append(dict(frame=i, image=name, displayed_utc=utc, fix=fix,
                            capture_epoch=times[str(i)], rgb_sha256=digest,
                            xwd_sha256=hashlib.sha256(source.read_bytes()).hexdigest()))
    (HERE / "frames.json").write_text(json.dumps(records, indent=2) + "\n")
    save_png(obs / "started.xwd", HERE / "player.png")
    for name in ("archive-comparison.json", "observation.log", "windows-started.txt"):
        shutil.copyfile(obs / name, HERE / name)
    lines = (obs / "release.log").read_text(errors="replace").splitlines()
    (HERE / "release-excerpt.log").write_text("\n".join(
        s for s in lines if "Open logfile" in s or "appload time" in s) + "\n")


if __name__ == "__main__":
    retain(Path(sys.argv[1]))
