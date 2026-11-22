"""Measure original stock ADS-B text rectangles in two read paths from three runs."""
import re
from pathlib import Path
from PIL import Image


ROOT = Path(__file__).resolve().parent.parent
LONG = ROOT / "gui-original-copter-adsb-thread-samples/long-window"
EXPOSE = ROOT / "gui-original-copter-adsb-expose-comparison"
BACKGROUND = (38, 39, 40)
# Windows can be multiline in xwininfo. Match the actual root-relative geometry.
WINDOW = re.compile(r'^\s*0x[\da-f]+ "([^"]+)": \(\)\s+(\d+)x(\d+)[+-]\d+[+-]\d+\s+\+(\d+)\+(\d+)', re.M)
REGIONS = {
    "ADSB Type (ADSB_TYPE)": (829, 16, 0),
    "Enable Avoidance using ADSB (AVD_ENABLE)": (829, 16, 0),
    "Description: Type of ADS-B hardware": (830, 43, 4765),
    "Description: Enable Avoidance using ADSB": (830, 43, 1166),
}


def crops(folder, sample, rendered):
    windows = WINDOW.findall((folder / f"windows-{sample}.txt").read_text())
    with Image.open(folder / f"screen-{sample}.png") as fb, Image.open(folder / f"root-{sample}.png") as root:
        screen, xroot = fb.convert("RGB"), root.convert("RGB")
        assert screen.size == xroot.size == (1280, 800)
        for prefix, (width, height, drawn) in REGIONS.items():
            match, = [item for item in windows if item[0].startswith(prefix)]
            w, h, x, y = map(int, match[1:])
            assert (w, h) == (width, height) and x + w <= screen.width and y + h <= screen.height
            box = (x, y, x+w, y+h)
            pixels = screen.crop(box)
            assert pixels.tobytes() == xroot.crop(box).tobytes()
            counts = {rgb: count for count, rgb in pixels.getcolors(w * h)}
            observed = w * h - counts.get(BACKGROUND, 0)
            assert observed == (drawn if rendered else 0), (folder, sample, prefix, observed)


def main():
    for folder, early, visible in [(LONG, "adsb-45", ["adsb-90"]),
                                   (EXPOSE, "untouched-start", ["before"]),
                                   (EXPOSE / "comparison", "untouched-start", ["before", "after-42"])]:
        crops(folder, early, rendered=False)
        for sample in visible:
            crops(folder, sample, rendered=True)
        print(f"{folder.relative_to(ROOT)}: verified blank baseline and {', '.join(visible)}")
    print("Each heading: 0 non-background pixels. Hardware description: 4765. Avoidance description: 1166.")


if __name__ == "__main__":
    main()
