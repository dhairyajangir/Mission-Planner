"""Compare the stock SETUP sidebar before and after the retained retry."""
from pathlib import Path
import re
import runpy

from PIL import Image


HERE = Path(__file__).resolve().parent
RUN = HERE / "connected"
ROW = re.compile(r'^\s*(0x[0-9a-f]+) "([^"]+)": \(\)\s+172x30\+0\+\d+\s+\+86\+(\d+)$')
PARTIAL = ["Loading", "Install Firmware", ">> Optional Hardware", ">> Advanced"]
FULL = ["Install Firmware", ">> Mandatory Hardware", ">> Optional Hardware", ">> Advanced"]


def sidebar(stage):
    lines = (RUN / f"windows-{stage}.txt").read_text(encoding="utf-8").splitlines()
    items = [m.groups() for line in lines if (m := ROW.fullmatch(line))]
    assert [int(y) for _, _, y in items] == [149, 179, 209, 239]
    return items


def text_masks(stage):
    with Image.open(RUN / f"{stage}.png") as frame:
        assert frame.size == (1280, 800)
        masks = []
        for top in (151, 181, 211, 241):
            rgb = frame.crop((89, top, 251, top + 26)).convert("RGB").tobytes()
            pixels = zip(rgb[::3], rgb[1::3], rgb[2::3])
            masks.append(bytes(min(p) > 150 and max(p) - min(p) < 25 for p in pixels))
        return masks


def verify():
    capture = runpy.run_path(str(HERE / "verify.py"))["verify"]()
    assert (capture["before_retry"], capture["after_retry"], capture["armed_heartbeats"]) == (12, 1431, 0)
    menus = {s: sidebar(s) for s in ["setup", "first-entry", "retry-progress", "after-release"]}
    for stage, items in menus.items():
        assert [title for _, title, _ in items] == (FULL if stage == "after-release" else PARTIAL)
    assert menus["first-entry"] == menus["retry-progress"]
    initial_id = menus["setup"][0][0]
    final_tree = (RUN / "windows-after-release.txt").read_text(encoding="utf-8")
    assert re.search(r'1x1\+0\+0\s+\+0\+0\n\s+\d+ children:\n\s*' +
                     initial_id + r' "Loading": \(\)\s+172x30\+0\+0\s+\+0\+0', final_tree)
    assert not any(item[0] == initial_id for item in menus["after-release"])

    before = text_masks("setup")
    after = text_masks("after-release")
    assert all(sum(mask) >= 150 for mask in before + after)
    assert before[1] == after[0] and before[2:] == after[2:]
    assert after[1] not in before and before[0] not in after
    assert sum(a != b for a, b in zip(after[1], after[2])) == 482

    relay = (RUN / "link.log").read_text(encoding="utf-8")
    before_gate, after_gate = relay.split("full forwarding active\n")
    for segment, count, indexes in [(before_gate, 66, 12), (after_gate, 2028, 1431)]:
        received = [int(i) for i in re.findall(r"^forward PARAM_VALUE index=(\d+) count=\d+$", segment, re.M)]
        numbered = set(received) - {65535}
        assert len(received) == count and 65535 in received and len(numbered) == indexes
        if indexes == 1431:
            assert numbered == set(range(1431))
    print("Stock scripted SETUP: four partial menu rows, four recovered menu rows, "
          "12 and 1431 distinct numbered parameter indices; stale Loading outside the displayed sidebar.")


if __name__ == "__main__":
    verify()
