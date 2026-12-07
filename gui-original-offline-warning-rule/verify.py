"""Replay the original Warning Manager's offline save and fresh-process readback."""
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from PIL import Image

HERE = Path(__file__).resolve().parent
RUN = HERE / "focused"
TEXT = "Offline rule test"


def image_region(path, box):
    with Image.open(path) as image:
        return image.convert("RGB").crop(box).tobytes()


def verify():
    manifest = json.loads((HERE / "reviewed-hashes.json").read_text())
    for name, expected in manifest.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected, name
    first_attempt = HERE / "disconnected"
    assert "Open MissionPlanner.GCSViews.InitialSetup" not in (first_attempt / "release.log").read_text(errors="replace")
    assert not list(first_attempt.glob("warnings-*.xml"))
    for attempt in (first_attempt, RUN):
        archive = json.loads((attempt / "archive-comparison.json").read_text())
        assert archive["matching"] == archive["release_files"] == 1317 and not archive["missing"] and not archive["changed"]
        assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
        observation = (attempt / "observation.log").read_text()
        assert re.findall(r"(?m)^\s*(\w+):\s+\d+", observation) == ["lo"]
    lines = [line for line in observation.splitlines() if line.startswith(("first","second","saved file"))]
    assert lines == [
        "first PID 25","first click SETUP 1","first click Advanced","first click Warning Manager",
        "first baseline: absent","first click add","first edit message","first click save",
        "saved file /home/test/.local/share/Mission Planner/warnings.xml","first process exited",
        "second PID 168","second click SETUP 1","second click Advanced","second click Warning Manager",
    ]
    for name in ("release.log", "release-second.log"):
        log = (RUN / name).read_text(encoding="utf8", errors="replace")
        assert re.findall(r"(?m)^Open MissionPlanner.GCSViews\.(\S+)", log) == [
            "FlightData","InitialSetup","ConfigurationView.ConfigAdvanced"]
    raw = (RUN / "warnings-saved.xml").read_bytes()
    assert raw == (RUN / "warnings-reopened.xml").read_bytes() and not (RUN / "warnings-before.xml").exists()
    xml = ET.fromstring(raw)
    assert xml.tag == "ArrayOfCustomWarning" and len(xml) == 1 and xml[0].tag == "CustomWarning"
    fields = {node.tag:node.text for node in xml[0]}
    assert fields == {"Name":"parent","Warning":"0","type":"SpeakAndText","RepeatTime":"10","ConditionType":"NONE","Text":TEXT}
    regions = {}
    for label in ("empty","added","edited","saved","reopened","settled"):
        tree = (RUN / ("manager-" + label + ".txt")).read_text()
        assert '"Save"' in tree and '"+"' in tree
        assert ('"NONE"' in tree) == (label != "empty")
        if label in ("reopened","settled"):
            assert '"' + TEXT + '"' in tree
        # Fixed box encloses the Message value rather than its static heading.
        pixels = image_region(RUN / ("client-" + label + ".png"), (505,56,698,73))
        assert pixels == image_region(RUN / ("screen-" + label + ".png"), (527,78,720,95))
        regions[label] = pixels
    assert len({regions["empty"],regions["added"],regions["edited"]}) == 3
    assert regions["edited"] == regions["saved"] and regions["reopened"] == regions["settled"]
    # Two pixels at the upper text edge differ after refocusing; the rest of the message region agrees.
    assert sum(regions["saved"][i:i+3] != regions["reopened"][i:i+3] for i in range(0,len(regions["saved"]),3)) <= 2
    return {"baseline_rules_file":"absent","rule_count":1,"message":TEXT,"condition":fields["ConditionType"],
            "saved_and_reopened_xml_equal":True,"process_ids":[25,168],"release_files":1317}


if __name__ == "__main__":
    print(json.dumps(verify(),indent=2))
