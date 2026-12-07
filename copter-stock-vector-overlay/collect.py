"""Copy each finished private Xvfb framebuffer into a viewable, lossless PNG."""
from pathlib import Path
import hashlib
import json
import shutil
import struct
import sys
import time
import zipfile
import zlib

def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

def png(data):
    h = struct.unpack(">25I", data[:100])
    header, version, fmt, depth, width, height = h[:6]
    assert (version, fmt, depth, h[7], h[11], h[14], h[15], h[16]) == (7, 2, 24, 0, 32, 0xff0000, 0xff00, 0xff)
    pixels = memoryview(data)[header + 12 * h[19]:]
    scan = bytearray()
    for row in range(height):
        bgra = bytes(pixels[row*h[12]:row*h[12]+width*4])
        rgb = bytearray(width*3)
        rgb[0::3], rgb[1::3], rgb[2::3] = bgra[2::4], bgra[1::4], bgra[0::4]
        scan.extend(b"\0" + rgb)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width,height,8,2,0,0,0)) + chunk(b"IDAT",zlib.compress(scan)) + chunk(b"IEND",b"")

if __name__ == "__main__":
    work, pkg, capture = map(Path, sys.argv[1:])
    copied = set()
    while True:
        for p in sorted((work / "obs").glob("*.xwd")):
            if p in copied: continue
            (capture / (p.stem + ".png")).write_bytes(png(p.read_bytes()))
            shutil.copyfile(p.with_suffix(".tree"), capture / (p.stem + ".tree"))
            copied.add(p)
        for name in ("actions.log", "wineboot.log"):
            p = work / "obs" / name
            if p.is_file(): shutil.copyfile(p, capture / name)
        if (work / "finished").exists(): break
        time.sleep(1)
    shutil.copyfile(work / "obs/release.log", capture / "release.log")
    archive = pkg.parent / "mission-planner-portable.zip"
    sha = lambda data: hashlib.sha256(data).hexdigest()
    with zipfile.ZipFile(archive) as z:
        entries = [m for m in z.infolist() if not m.is_dir()]
        changed = [m.filename for m in entries if not (work / "app" / m.filename).is_file() or sha(z.read(m)) != sha((work / "app" / m.filename).read_bytes())]
        result = dict(files=len(entries), changed_or_missing=changed, zip_sha256=sha(archive.read_bytes()))
        (capture / "release-comparison.json").write_text(json.dumps(result, indent=2)+"\n")
