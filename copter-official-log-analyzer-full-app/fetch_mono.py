"""Fetch the published Wine Mono archive, checking each HTTP byte range."""
import concurrent.futures
import hashlib
from pathlib import Path
import sys
import urllib.request


URL = "https://github.com/wine-mono/wine-mono/releases/download/wine-mono-8.1.0/wine-mono-8.1.0-x86.tar.xz"
SIZE = 40854944
STEP = 1048576


def fetch(scratch, selected=()):
    pieces = scratch / "verified-mono-ranges"
    pieces.mkdir(exist_ok=True)
    def part(start):
        end = min(start + STEP, SIZE) - 1
        output = pieces / str(start)
        if output.exists() and output.stat().st_size == end-start+1:
            return start
        for attempt in range(4):
            request = urllib.request.Request(f"{URL}?range={start}&attempt={attempt}",
                                             headers={"Range": f"bytes={start}-{end}"})
            try:
                with urllib.request.urlopen(request, timeout=55) as response:
                    assert response.status == 206
                    assert response.headers["Content-Range"] == f"bytes {start}-{end}/{SIZE}"
                    data = response.read()
                assert len(data) == end - start + 1
                output.write_bytes(data)
                return start
            except (OSError, AssertionError) as exc:
                print(f"Range {start} attempt {attempt+1}: {exc}", flush=True)
                if attempt == 3:
                    raise

    offsets = [index*STEP for index in selected] if selected else list(range(0, SIZE, STEP))
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(part, offset) for offset in offsets]
        for number, done in enumerate(concurrent.futures.as_completed(futures), 1):
            done.result()
            print(f"{number}/{len(offsets)}", flush=True)
    if selected:
        return
    destination = scratch / "wine-mono-complete.tar.xz"
    with destination.open("xb") as writer:
        for offset in offsets:
            writer.write((pieces / str(offset)).read_bytes())
    print(hashlib.sha256(destination.read_bytes()).hexdigest(), destination)


if __name__ == "__main__":
    fetch(Path(sys.argv[1]), [int(x) for x in sys.argv[2:]])
