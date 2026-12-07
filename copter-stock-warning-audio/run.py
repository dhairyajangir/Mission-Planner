"""Capture a benign EQ warning and its GT control using stock Mission Planner."""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
BASE = Path("/tmp/mission-planner-original-gui-nov21/root")
PRIOR = REPO / "gui-original-offline-warning-rule/focused"
ZIP = REPO / "mission-planner-portable.zip"


def capture(packages, dest, case, child_path):
    dest.mkdir(parents=True, exist_ok=False)
    scratch = Path(tempfile.mkdtemp(prefix="mp-stock-tts-"))
    print(scratch, flush=True)
    evidence = scratch / "evidence"
    evidence.mkdir()
    app = scratch / "app"
    app.mkdir()
    if case != "reference":
        subprocess.run(["unzip", "-q", ZIP, "-d", app], check=True)
    for filename in ["festivalrc", "sink.sh", "guest.sh", "child-env.sh"]:
        shutil.copyfile(HERE / filename, evidence / filename)
    profile = ET.parse(PRIOR / "initial-user-config.xml")
    ET.SubElement(profile.getroot(), "AutoConnect").text = "[]"
    ET.SubElement(profile.getroot(), "speechenable").text = "true"
    profile.write(evidence / "config.xml", encoding="utf-8", xml_declaration=True)
    alerts = ET.parse(PRIOR / "warnings-saved.xml")
    rule = alerts.find("CustomWarning")
    for key, value in {"Name": "alt", "Warning": "0", "ConditionType": case if case != "reference" else "EQ",
                       "Text": "Offline audio check", "RepeatTime": "7", "type": "SpeakAndText"}.items():
        rule.find(key).text = value
    alerts.write(evidence / "warnings.xml", encoding="utf-8", xml_declaration=True)
    extra = packages.resolve() / "extra"
    libpath = Path("usr/lib/x86_64-linux-gnu")
    command = [BASE / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
               "--cap-drop", "ALL", "--clearenv", "--ro-bind", BASE, "/", "--proc", "/proc",
               "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home/test", "--tmpfs", "/var/lib/xkb",
               "--ro-bind", extra, "/tmp/tts",
               "--bind", app, "/opt/mp", "--bind", evidence, "/evidence", "--chdir", "/opt/mp"]
    for directory in ("usr/share", "usr/lib"):
        command.extend(["--tmpfs", "/" + directory])
        for old in sorted((BASE / directory).iterdir()):
            target = "/" + directory + "/" + old.name
            if old.is_symlink():
                command.extend(["--symlink", os.readlink(old), target])
            else:
                command.extend(["--ro-bind", old, target])
        command.extend(["--ro-bind", extra / directory / "festival", "/" + directory + "/festival"])
    # Present the distribution's ordinary executable and library paths to the
    # stock child process, independently of any PATH set during app startup.
    for directory, additions in ((Path("usr/bin"), ["festival"]),
                                 (libpath, [p.name for p in (extra / libpath).iterdir()])):
        merged = scratch / ("merged-" + directory.name)
        merged.mkdir()
        original = "/tmp/original-" + directory.name
        command.extend(["--ro-bind", BASE / directory, original])
        for entry in (BASE / directory).iterdir():
            (merged / entry.name).symlink_to(original + "/" + entry.name)
        for name in additions:
            if not (merged / name).is_symlink():
                (merged / name).symlink_to("/tmp/tts/" + str(directory / name))
        command.extend(["--ro-bind", merged, "/" + str(directory)])
    env = {"PATH": "/usr/bin:/bin:/tmp/tts/usr/bin",
           "LD_LIBRARY_PATH": "/usr/lib/x86_64-linux-gnu/pulseaudio",
           "HOME": "/home/test", "USER": "test", "LANG": "C.UTF-8", "DISPLAY": ":63",
           "XDG_CONFIG_HOME": "/home/test/.config", "XDG_DATA_HOME": "/home/test/.local/share",
           "LIBGL_ALWAYS_SOFTWARE": "1"}
    if child_path == "diagnose":
        env["BASH_ENV"] = "/evidence/child-env.sh"
    elif child_path == "inherit":
        env["LD_LIBRARY_PATH"] += ":/usr/bin:/bin"
    for key, value in env.items():
        command.extend(["--setenv", key, value])
    process = subprocess.run([*command, "/bin/bash", "/evidence/guest.sh", case], timeout=160)
    for name in ["guest.log", "tts.wav", "sink.log", "config.xml", "warnings.xml", "child-env.log"]:
        if (evidence / name).exists() and (case != "reference" or name not in ["config.xml", "warnings.xml"]):
            shutil.copyfile(evidence / name, dest / name)
    if case != "reference" and (evidence / "release.log").exists():
        lines = (evidence / "release.log").read_text(errors="replace").splitlines()
        wanted = ("TTS: ", "appload time", "Failed to read Warning", "SIOD ERROR", "festival:", "error while loading")
        (dest / "release-excerpt.log").write_text("\n".join(s for s in lines if any(w in s for w in wanted)) + "\n")
        check = REPO / "gui-original-mono-evidence-20261122/runtime/compare_archive.py"
        subprocess.run([sys.executable, check, ZIP, app, dest / "archive-comparison.json"], check=True)
    process.check_returncode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("case", choices=["EQ", "GT", "reference"])
    parser.add_argument("--child-path", choices=["original", "diagnose", "inherit"], default="inherit")
    args = parser.parse_args()
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    capture(args.packages, args.destination, args.case, args.child_path)
