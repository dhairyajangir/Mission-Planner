"""Compare the archived opening frame and release scan with the original Copter log."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
SESSION = HERE.parent / "gui-original-copter-log-browser"
SAMPLE = HERE.parent / "sitl-evidence/nonempty-log-probe/downloaded.bin"


def check_frame(manifest):
    raw = gzip.decompress((HERE / "screen-open-log.xwd.gz").read_bytes())
    assert sha256(raw).hexdigest() == manifest["source_sha256"]["screen-open-log.xwd"]
    header = struct.unpack_from(">25I", raw)
    header_size, version, pixel_format, depth, width, height = header[:6]
    assert (version, pixel_format, depth, width, height) == (7, 2, 24, 1280, 800)
    assert (header[7], header[11], header[12]) == (0, 24, 5120)
    pixels = raw[header_size + 12 * header[19]:]  # XWDColor table precedes the scanlines.
    assert len(pixels) == height * header[12]
    image = Image.frombytes("RGB", (width, height), pixels, "raw", "BGR", header[12])
    with Image.open(HERE / "open-log.png") as saved:
        assert ImageChops.difference(image, saved.convert("RGB")).getbbox() is None
    tree = (HERE / "opening-windows.txt").read_bytes()
    assert sha256(tree).hexdigest() == "9a3eda0fb94738148fa768be71425d8821cad6a500515ca054ee5ab4dce8bbc5"
    assert b'"Scanning File": ()  235x117+12+9  +510+253' in tree
    assert image.crop((510, 253, 745, 370)).getbbox() is None  # No painted label in this client area.


def record_counts(data):
    sizes = {128: 89}
    names = {128: "FMT"}
    complete = Counter()
    offset = 0
    while offset < len(data):
        assert data[offset:offset + 2] == b"\xa3\x95", offset
        kind = data[offset + 2]
        if kind == 128:
            type_id, size, name = struct.unpack_from("<BB4s", data, offset + 3)
            sizes[type_id] = size
            names[type_id] = name.rstrip(b"\0").decode("ascii")
        size = sizes[kind]
        assert size >= 3, (offset, kind)
        if offset + size > len(data):
            return complete, (names[kind], offset, size, len(data) - offset)
        complete[names[kind]] += 1
        offset += size
    return complete, None


def verify():
    manifest = json.loads((HERE / "provenance.json").read_text())
    assert manifest["session"] == "logbrowse-n5mo4s3u"
    for name in ["observation.log", "archive-comparison.json"]:
        assert sha256((SESSION / name).read_bytes()).hexdigest() == manifest["source_sha256"][name]
    check_frame(manifest)
    data = SAMPLE.read_bytes()
    assert sha256(data).hexdigest() == "80f2d22edb979b0e9fc219da3c2dbc3a0ff4b86a7d8611728276bc5732041d6d"
    complete, final = record_counts(data)
    assert final == ("MAG", 5660641, 35, 31) and complete["MAG"] == 2564
    evidence = (HERE / "load-excerpt.log").read_bytes()
    assert sha256(evidence).hexdigest() == "7665d1894ecc8d8bbd3a594742ad82fcd03910e823cdfc45014417c302145ba5"
    text = evidence.decode()
    counts = re.findall(r"^Seen (\w+) count (\d+)$", text, re.M)
    reported = {name: int(n) for name, n in counts}
    assert len(reported) == len(counts) == 61
    assert reported == complete + Counter({final[0]: 1})
    assert sum(complete.values()) == 140847
    assert "DFLogBuffer-linecount: 140848 time(ms): 14810.442" in text
    stages = ["Scanning File", "Seen MAG count 2565", "DFLogBuffer-linecount:", "LoadLog Done", "Loading.Close()"]
    offsets = [text.index(stage) for stage in stages]
    assert offsets == sorted(offsets)
    return len(reported), sum(complete.values()), reported["MAG"]


if __name__ == "__main__":
    families, complete, mag = verify()
    print(f"{families} stock scan counts matched {complete} complete records and the final partial MAG. The scan counted {mag} MAG headers.")
