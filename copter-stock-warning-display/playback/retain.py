"""Retain pixel counts for every sample and PNGs for inspected boundary frames."""
import csv
from pathlib import Path
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def retain(work):
    obs = work / "obs"
    for name in ("warnings.xml", "archive-comparison.json", "observation.log", "windows-started.txt"):
        shutil.copyfile(obs / name, HERE / name)
    keys = ("Open logfile", "ProcessCommandLine: file", "appload time", "FW Desc ", "Data Dir ")
    (HERE / "release-excerpt.log").write_text("\n".join(s for s in (obs/"release.log").read_text(errors="replace").splitlines()
                                                    if any(x in s for x in keys))+"\n")
    with (HERE/"frame-samples.csv").open("w", newline="") as dst:
        out = csv.writer(dst)
        out.writerow(("frame","capture_epoch_s","gold_pixels","default_pixels"))
        for idx, stamp in csv.reader((obs/"times.csv").read_text().splitlines()):
            src = obs / "frames" / f"{idx}.xwd"
            buf = src.read_bytes()
            head = struct.unpack_from(">25I",buf)
            assert head[4:6] == (1280,800) and head[7] == 0 and head[11:13] == (32,5120)
            assert head[14:17] == (0xff0000,0x00ff00,0x0000ff)
            off = head[0] + head[19]*12
            roi = [buf[off+y*5120+98*4:off+y*5120+233*4] for y in range(424,499)]
            assert all(len(s)==135*4 for s in roi)
            def count(pixel):
                return sum(sum(line[pos:pos+4] == pixel for pos in range(0,len(line),4)) for line in roi)
            out.writerow((idx, stamp, count(bytes.fromhex("00d7ff00")), count(bytes.fromhex("28272600"))))
            if int(idx) in (18,19,23,26,27):
                subprocess.run(["convert",src,"-strip",HERE/f"frame-{idx}.png"],check=True)
    subprocess.run(["convert",obs/"started.xwd","-strip",HERE/"telemetry-playing.png"],check=True)


if __name__ == "__main__":
    retain(Path(sys.argv[1]))
