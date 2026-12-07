"""Check the original GUI's warning audio against the negative case and Festival."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import struct
import wave
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
TEXT = "Offline audio check"
WAV_HASH = "ea988a248ebd70dbc131b2f6d50c79d803344a1af4f39a6dd0a502616a1ecb20"
ZIP_HASH = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"


def read(directory, file):
    return (directory / file).read_text(encoding="utf-8")


def hash_file(path):
    h = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def check_run(path, condition, positive):
    log = read(path, "guest.log")
    assert "No sound device or prior WAV" in log and "/usr/bin/festival" in log
    assert re.findall(r"^\s*(\S+):\s+\d", log, re.M) == ["lo"]
    assert 'Mission Planner 1.3.83 build 1.3.9384.38258' in log
    stamps = re.findall(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$", log, re.M)
    start, end = [dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ") for s in stamps]
    assert (end - start).total_seconds() >= 20
    xml = ET.parse(path / "warnings.xml")
    assert len(xml.findall("CustomWarning")) == 1
    rule = xml.find("CustomWarning")
    assert {f.tag: f.text for f in rule} == dict(Name="alt", Warning="0", type="SpeakAndText",
            RepeatTime="7", ConditionType=condition, Text=TEXT)
    config = ET.parse(path / "config.xml")
    assert config.findtext("speechenable") == "true" and config.findtext("AutoConnect") == "[]"
    archive = json.loads(read(path, "archive-comparison.json"))
    assert archive["release_files"] == archive["matching"] == 1317
    assert archive["missing"] == archive["changed"] == [] and archive["archive_sha256"] == ZIP_HASH
    release = read(path, "release-excerpt.log")
    assert "appload time" in release and "TTS: init, mono = True" in release
    events = re.findall(r"TTS: say (.*)", release)
    assert all(event == TEXT for event in events)
    if positive:
        assert len(events) > 0 and "WAV present at end: yes" in log
        assert read(path, "sink.log").splitlines() == [WAV_HASH + "  /evidence/tts.wav"] * len(events)
    else:
        assert len(events) == 0 and "WAV present at end: no" in log
        assert not (path / "sink.log").exists() and not (path / "tts.wav").exists()
    return len(events)


def check_archived_launch_intervals():
    """The logged time is the Bash child's StartTime, rendered to whole seconds."""
    expected = {
        "positive": (7, 7),
        "negative": (),
        "matched-true": (8, 7, 7),
        "speech-enabled": (8, 7, 7),
    }
    for name, intervals in expected.items():
        case = HERE / name
        rule = ET.parse(case / "warnings.xml").find("CustomWarning")
        assert rule.findtext("RepeatTime") == "7"
        release = read(case, "release-excerpt.log")
        events = re.findall(r"^INFO MissionPlanner\.Utilities\.Speech - TTS: (start|say) (.+)$",
                            release, re.M)
        count = len(intervals) + 1 if intervals else 0
        assert [kind for kind, value in events] == ["start", "say"] * count, name
        assert all(value == TEXT for kind, value in events if kind == "say"), name
        times = [dt.datetime.strptime(value, "%m/%d/%Y %H:%M:%S")
                 for kind, value in events if kind == "start"]
        gaps = tuple((after - before).total_seconds() for before, after in zip(times, times[1:]))
        assert gaps == intervals, (name, gaps)
    # Same persisted EQ rule in the speech-lookup failure and both successful cases.
    for name in ("matched-true", "speech-enabled"):
        assert read(HERE / name, "warnings.xml") == read(HERE / "positive", "warnings.xml")
    assert not (HERE / "matched-true" / "sink.log").exists()
    speech = (HERE.parent / "mission-planner-1.3.83-source/Utilities/Speech.cs").read_text(encoding="utf-8-sig")
    start = speech.index('_speechlinux.StartInfo.FileName = "/bin/bash"')
    stamp = speech.index('log.Info("TTS: start " + _speechlinux.StartTime)', start)
    assert start < speech.index("_speechlinux.Start();", start) < stamp < speech.index("(SayText", stamp)


def verify(folder):
    first, second = folder / "positive", folder / "negative"
    count = check_run(first, "EQ", True)
    check_run(second, "GT", False)
    assert (first / "config.xml").read_bytes() == (second / "config.xml").read_bytes()
    assert read(first, "warnings.xml").replace(">EQ<", ">GT<") == read(second, "warnings.xml")
    assert not (first / "child-env.log").exists() and not (second / "child-env.log").exists()
    reference = folder / "reference-matched"
    actual = first / "tts.wav"
    assert actual.read_bytes() == (reference / "tts.wav").read_bytes() and hash_file(actual) == WAV_HASH
    assert read(reference, "sink.log").strip() == WAV_HASH + "  /evidence/tts.wav"
    with wave.open(str(actual)) as wav:
        assert wav.getparams()[:4] == (1, 2, 16000, 29121) and wav.getcomptype() == "NONE"
        samples = [v[0] for v in struct.iter_unpack("<h", wav.readframes(wav.getnframes()))]
    assert (min(samples), max(samples)) == (-15792, 31049)
    archive = HERE.parent / "mission-planner-portable.zip"
    assert hash_file(archive) == ZIP_HASH
    with zipfile.ZipFile(archive) as source:
        assert hashlib.sha256(source.read("MissionPlanner.exe")).hexdigest() == (
            "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a")
    if folder == HERE:
        assert count == 3 and len(read(HERE, "packages.sha256").splitlines()) == 71
        check_archived_launch_intervals()
        failed = HERE / "matched-true"
        assert "festival: command not found" in read(failed, "release-excerpt.log")
        assert "WAV present at end: no" in read(failed, "guest.log")
        fixed = HERE / "speech-enabled"
        assert read(fixed, "child-env.log").count("selected /usr/bin/festival") == 4
        assert read(fixed, "sink.log").splitlines() == [WAV_HASH + "  /evidence/tts.wav"] * 4
    print(f"Stock EQ warning: {count} matching WAV writes; GT control: 0. Independent reference is byte-identical.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE)
    verify(parser.parse_args().out.resolve())
