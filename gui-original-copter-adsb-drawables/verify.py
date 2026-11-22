"""Verify the original pop-out and distinguish stale pixels from ADS-B content."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy

from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def rgb(name):
    with Image.open(HERE / (name + ".png")) as image:
        return image.convert("RGB")


def collect():
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317 and not archive["changed"] and not archive["missing"]
    observation = (HERE / "observation.log").read_text()
    assert "normal double click ADSB navigation row" in observation
    assert "second double click" not in observation
    assert "ConfigADSB ADSB" in (HERE / "release.log").read_text(errors="replace")
    assert "Activate Done" in (HERE / "release.log").read_text(errors="replace")
    assert "ExposureReference" in (HERE / "windows-covered.txt").read_text()
    assert "ExposureReference" not in (HERE / "windows-exposed.txt").read_text()
    colors = {}
    handle = None
    for stage in ("before", "exposed"):
        tree = (HERE / ("windows-" + stage + ".txt")).read_text()
        found = re.search(r'^     (0x\w+) "ADSB": \(\)  911x592', tree, re.M)
        assert found
        if handle:
            assert found[1] == handle
        handle = found[1]
        subtree = tree[found.end():].split("\n     0x", 1)[0]
        assert all(n in subtree for n in ("Flight Identification:", "Aircraft Registration", "ADSB Type (ADSB_TYPE)", "AVD_ENABLE"))
        for leaf in ("top", "flightid", "registration", "type"):
            part = leaf + "-" + stage
            bounds = (HERE / ("geometry-" + part + ".txt")).read_text()
            assert "Map State: IsViewable" in bounds
            x, y, w, h = [int(re.search(field + r":\s+(\d+)", bounds)[1]) for field in
                         ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height")]
            direct = rgb("client-" + part)
            box = (x, y, x+w, y+h)
            assert direct.size == (w, h)
            for capture in ("screen-", "root-"):
                assert rgb(capture + stage).crop(box).tobytes() == direct.tobytes()
            colors[part] = len(direct.getcolors(w*h))
    # Includes the xmessage text and the client area underneath it.
    sample = (274, 155, 916, 595)
    original, covered, restored = [rgb("screen-" + s).crop(sample) for s in ("before", "covered", "exposed")]
    assert original.tobytes() != covered.tobytes() == restored.tobytes()
    reference_colors = len(covered.getcolors(covered.width*covered.height))
    mandatory = rgb("screen-mandatory").crop((260, 152, 1180, 670))
    assert len(mandatory.getcolors(mandatory.width*mandatory.height)) > 10
    assert rgb("screen-mandatory").crop((86,179,258,209)).tobytes() == rgb("client-mandatory-menu").tobytes()
    codec = runpy.run_path(str(REPO / "gui-original-copter-adsb-display/verify.py"))
    messages = list(codec["records"](gzip.decompress((HERE / "vehicle.tlog.gz").read_bytes())))
    heartbeats = [body for _, sid, cid, kind, body in messages if (sid, cid, kind) == (1, 1, 0)]
    assert heartbeats and all(not body[6] & 128 for body in heartbeats)
    assert not any(kind == 246 or (sid == 255 and kind == 23) for _, sid, _, kind, _ in messages)
    return {"release_members": 1317, "top_level": handle, "client_colors": colors,
            "reference_sample_pixels": original.width*original.height, "reference_sample_colors": reference_colors,
            "disarmed_heartbeats": len(heartbeats), "decoded_packets": len(messages),
            "decoded_adsb_reports": 0, "gcs_param_sets": 0,
            "artifact_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob("*.png"))}}


def verify():
    observed = collect()
    assert observed == json.loads((HERE / "verification.json").read_text())
    return observed


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--record"]:
        (HERE / "verification.json").write_text(json.dumps(collect(), indent=2) + "\n", encoding="utf8")
    print(json.dumps(verify(), indent=2))
