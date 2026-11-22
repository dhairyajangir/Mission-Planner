#!/usr/bin/env python3
"""Run the snapshot mavlink generator (mavgen) on good and malformed XML.

    python research-tools/org-mavlink-mavgen.py <mavlink-checkout> <workdir> <out.json>

<mavlink-checkout> is a copy of ardupilot modules/mavlink (e03dad4) whose
pymavlink (eb88edf) is installed in the running interpreter. Generated code goes
to <workdir>; only the summary JSON is retained as evidence. Then a small C
program built from the generated C headers round-trips a HEARTBEAT and feeds a
corrupted copy (see org-mavlink-c-roundtrip.c).
"""
import json
import os
import subprocess
import sys

GOOD_BASE = """<?xml version="1.0"?>
<mavlink><version>3</version><dialect>0</dialect>
<messages>{msgs}</messages></mavlink>"""

MALFORMED = {
    "duplicate_message_id": """
      <message id="42000" name="A_ONE"><description>x</description><field type="uint8_t" name="a">a</field></message>
      <message id="42000" name="A_TWO"><description>x</description><field type="uint8_t" name="b">b</field></message>""",
    "unknown_field_type": """
      <message id="42001" name="BAD_TYPE"><description>x</description><field type="uint7_t" name="a">a</field></message>""",
    "payload_over_255": """
      <message id="42002" name="TOO_BIG"><description>x</description>
      <field type="uint8_t[200]" name="a">a</field><field type="uint8_t[100]" name="b">b</field></message>""",
    "message_id_over_24bit": """
      <message id="16777300" name="ID_BIG"><description>x</description><field type="uint8_t" name="a">a</field></message>""",
    "duplicate_field_name": """
      <message id="42003" name="DUP_FIELD"><description>x</description>
      <field type="uint8_t" name="a">a</field><field type="uint16_t" name="a">a</field></message>""",
    "not_well_formed_xml": """<message id="42004" name="BROKEN"><field type="uint8_t" name="a">""",
}


def mavgen(xml, lang, out, validate=True):
    cmd = [sys.executable, "-m", "pymavlink.tools.mavgen", "--lang", lang,
           "--wire-protocol", "2.0", "--output", out, xml]
    if not validate:
        cmd.insert(3, "--no-validate")
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    tail = (p.stdout + p.stderr).strip().splitlines()[-6:]
    return {"cmd": " ".join(cmd[1:]), "rc": p.returncode, "tail": tail}


def use_oversize(path):
    """Pack and re-parse the 300-byte-payload message that mavgen accepted."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("oversize", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        tx = mod.MAVLink(None, 1, 1)
        buf = tx.too_big_encode(list(range(200)), list(range(100))).pack(tx)
        res = {"packed_len": len(buf), "len_byte": buf[1]}
        rx = mod.MAVLink(None, 2, 1)
        rx.robust_parsing = True
        got = rx.parse_buffer(buf) or []
        res["parsed"] = [(m.get_type(), getattr(m, "reason", None)) for m in got]
        return res
    except Exception as e:
        return {"raised": type(e).__name__, "message": str(e)[:200]}


def main():
    checkout, work, out_json = sys.argv[1:4]
    os.makedirs(work, exist_ok=True)
    apm = os.path.join(checkout, "message_definitions", "v1.0", "ardupilotmega.xml")
    r = {"ardupilotmega_xml": apm}
    os.makedirs(os.path.join(work, "py"), exist_ok=True)
    r["good_python"] = mavgen(apm, "Python3", os.path.join(work, "py", "apm.py"))
    r["good_c"] = mavgen(apm, "C", os.path.join(work, "c"))
    r["malformed"] = {}
    for name, body in MALFORMED.items():
        path = os.path.join(work, "bad_%s.xml" % name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(GOOD_BASE.format(msgs=body))
        r["malformed"][name] = {
            "validate": mavgen(path, "Python3", os.path.join(work, "bad_" + name + ".py")),
            "no_validate": mavgen(path, "Python3", os.path.join(work, "bad_nv_" + name + ".py"), False),
        }
    r["payload_over_255_use"] = use_oversize(os.path.join(work, "bad_payload_over_255.py"))
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(r, fh, indent=1)
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
