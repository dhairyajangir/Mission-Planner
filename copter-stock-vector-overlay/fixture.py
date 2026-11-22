"""Make matching one-point and empty layers using the earlier checked GeoPackage fixture."""
import argparse
from pathlib import Path
import runpy
import sqlite3
import struct

HERE = Path(__file__).resolve().parent


def build(directory, x, y):
    make_input = runpy.run_path(str(HERE.parent / "copter-offline-vector-import/verify.py"))["make_input"]
    for name in ("point", "empty"):
        path = directory / (name + ".gpkg")
        if path.exists():
            raise FileExistsError(path)
        make_input(path)
        with sqlite3.connect(path) as db:
            if name == "point":
                geometry = b"GP\x00\x01" + struct.pack("<iBIdd", 4326, 1, 1, x, y)
                db.execute("UPDATE samples SET geom = ?", (geometry,))
                db.execute("UPDATE gpkg_contents SET min_x=?, max_x=?, min_y=?, max_y=?", (x,x,y,y))
            else:
                db.execute("DELETE FROM samples")
                db.execute("UPDATE gpkg_contents SET min_x=NULL, max_x=NULL, min_y=NULL, max_y=NULL")
        db.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("directory", type=Path)
    cli.add_argument("x", type=float)
    cli.add_argument("y", type=float)
    args = cli.parse_args()
    build(args.directory, args.x, args.y)
