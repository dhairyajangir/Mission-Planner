"""Compare extracted release IL, existing REA call sites and the saved GUI cases."""
import argparse
import hashlib
from pathlib import Path
import re
import sqlite3
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INDEX = ROOT / "mission-planner-binary-evidence/rea-supporting-index.sqlite"
RECORDED = HERE / "release-il.txt"
ASSEMBLY = "MissionPlanner.ArduPilot.dll"
ROLES = {
    "upload.entry": "0x06000670", "upload.body": "0x06000916",
    "count.entry": "0x0600047d", "count.body": "0x0600081a",
    "dispatch.entry": "0x06000482", "dispatch.body": "0x06000810",
    "integer-item.entry": "0x06000484", "integer-item.body": "0x06000814",
}
EXPECTED_PACKETS = {"MISSION_REQUEST": 40, "MISSION_REQUEST_INT": 51, "MISSION_ACK": 47,
                    "MISSION_ITEM_INT": 73, "MISSION_COUNT": 44}


def verify():
    raw = RECORDED.read_text(encoding="utf-8")
    packets = {name: int(number) for name, number in re.findall(r"(?m)^PACKET (\w+) (\d+)$", raw)}
    assert packets == EXPECTED_PACKETS
    methods = {}
    for role, token, block in re.findall(r"(?ms)^METHOD (\S+) token=(\S+)[^\n]*\n(.*?)^END \1$", raw):
        assert role not in methods and token == ROLES[role]
        methods[role] = block
    assert methods.keys() == ROLES.keys()
    assert hashlib.sha256(INDEX.read_bytes()).hexdigest() == "81e26a1f6c5271a3e3041777fb5fb2b3e9e4251a79e7fefc357da27a0cbea50e"

    with sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True) as conn:
        for role, token in ROLES.items():
            rows = conn.execute("SELECT name, body_status FROM methods WHERE assembly=? AND token=?",
                                (ASSEMBLY, token)).fetchall()
            assert len(rows) == 1 and rows[0][1] == "present"
            if role.endswith(".body"):
                assert rows[0][0] == "MoveNext"
            calls = conn.execute(
                "SELECT il_offset, target_name FROM calls WHERE assembly=? AND caller_token=?",
                (ASSEMBLY, token),
            ).fetchall()
            il = methods[role].splitlines()
            for offset, name in calls:
                if name in {"get_msgid", "setWPTotalAsync", "setWPAsync", "set_Item"}:
                    assert any(line.startswith(f"{offset:04x} ") and f"::{name}(" in line for line in il)
    count = methods["count.body"]
    item = methods["integer-item.body"]
    comparisons = r"::get_msgid\(\)\n[0-9a-f]+ ldc\.i4\.s (\d+)\n[0-9a-f]+ bne\.un "
    assert [int(x) for x in re.findall(comparisons, count)] == [40, 51, 47]
    assert [int(x) for x in re.findall(comparisons, item)] == [47, 40]
    assert "036b bne.un IL_0077" in item and "007d ldc.r8 450" in item
    assert "0070 ldc.i4.s 10" in item and "00f8 ldstr Timeout on read - setWP" in item
    assert "::setWPAsync(MAVLink/mavlink_mission_item_int_t)" in methods["dispatch.body"]
    upload = methods["upload.body"]
    assert upload.index("::setWPTotalAsync(") < upload.index("::setWPAsync(")
    assert item.index("::fencepoints") < item.index("02f6 callvirt") < item.index("mavlink_mission_ack_t::type")
    assert "035e leave IL_0615" in item
    assert "055f ldloc.s V_4\n0561 brfalse IL_05fc" in upload
    assert "056e ldstr Upload" in upload and "058a ldstr  failed" in upload
    subprocess.run([sys.executable, "-B", ROOT / "copter-stock-fence-refusal/verify.py"], check=True)
    print("PASS archived upload IL, REA call sites and stock packet outcomes agree")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, help="Original release ZIP for fresh IL extraction")
    p.add_argument("--cecil", type=Path, default=ROOT / "research-tools/Mono.Cecil.dll")
    args = p.parse_args()
    verify()
    if args.archive:
        replay = subprocess.check_output([
            "pwsh", "-NoProfile", "-File", HERE / "inspect.ps1", "-Archive", args.archive,
            "-CecilPath", args.cecil,
        ], encoding="utf-8")
        assert replay.splitlines() == RECORDED.read_text(encoding="utf-8").splitlines()
        print("PASS fresh archive IL matches saved extraction")


if __name__ == "__main__":
    main()
