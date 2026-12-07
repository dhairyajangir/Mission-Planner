"""Check the retained original selector screen, application log, and guest state."""
import hashlib
import json
from pathlib import Path
import re
import struct

HERE = Path(__file__).resolve().parent
ZIP = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"

def check(ok, name):
    if not ok:
        raise ValueError(name)

def verify():
    digests = json.loads((HERE / "frames.json").read_text())
    check(set(digests) == {"startup", "simulation", "settled"}, "Captured frames")
    for name, digest in digests.items():
        data = (HERE / (name + ".png")).read_bytes()
        check(hashlib.sha256(data).hexdigest() == digest and struct.unpack(">II", data[16:24]) == (1280, 800), name)
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    check(archive["archive_sha256"] == ZIP and archive["matching"] == archive["release_files"] == 1317
          and not archive["missing"] and not archive["changed"], "Archive comparison")
    obs = (HERE / "observation.log").read_text()
    check(re.findall(r"^\s*(\w+):\s+\d+", obs, re.M) == ["lo"], "Private network")
    check("Clicked SIMULATION toolbar once." in obs and "no input to the Simulation page." in obs, "Navigation")
    labels = ("Please select a firmware to run", "Home Location - Drag Me", "Options", "Advanced users only",
              "Plane", "Rover", "Multirotor", "Helicopter", "Latest (Dev)", "Sim Speed", "Heading",
              "Model", "Extra command line", "Wipe", "0", "1")
    tree = (HERE / "controls.txt").read_text()
    check(all(f'"{s}"' in tree for s in labels), "Selector control tree")
    trace = (HERE / "release-excerpt.log").read_text()
    check("Open MissionPlanner.GCSViews.SITL Simulation" in trace, "Original module")
    for stage in ("before", "after"):
        check(not (HERE / f"{stage}-cache.txt").read_text().strip(), stage + " guest SITL cache")
        processes = (HERE / f"{stage}-processes.txt").read_text().splitlines()
        check(set(processes) == {"bwrap", "Xvfb", "bash", "Base Thread"}, stage + " guest processes")
        check(not any(l.lower().startswith(("ardu", "sitl", "sim_vehicle")) for l in processes), stage + " simulator process")
    return {"module": "MissionPlanner.GCSViews.SITL", "firmware_choices": ["Plane", "Rover", "Multirotor", "Helicopter"],
            "firmware_channel": "Latest (Dev)", "heading": 0, "sim_speed": 1,
            "simulator_launched": False, "downloaded_simulator_files": 0, "original_release_files": 1317}

if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
