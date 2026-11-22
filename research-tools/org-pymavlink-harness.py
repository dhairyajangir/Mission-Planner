#!/usr/bin/env python3
"""Bounded pymavlink encode/parse harness with fault injection (no live link).

Run with a Python where the ArduPilot snapshot's pymavlink
(modules/mavlink/pymavlink, gitlink eb88edf) is installed, e.g.
    python research-tools/org-pymavlink-harness.py org-repos-evidence/pymavlink/harness.json

Every case records what the library actually did (returned message, returned
bad-data object, raised exception). Nothing is sent anywhere.
"""
import json
import math
import struct
import sys
import traceback

import pymavlink
from pymavlink.dialects.v20 import ardupilotmega as mav2
from pymavlink.dialects.v10 import ardupilotmega as mav1

KEY_A = bytes(range(32))
KEY_B = bytes(range(1, 33))


def link(dialect, sysid=1, comp=1, robust=False):
    m = dialect.MAVLink(None, srcSystem=sysid, srcComponent=comp)
    m.robust_parsing = robust
    return m


def describe(objs):
    out = []
    for o in objs or []:
        d = {"type": o.get_type()}
        if o.get_type() == "BAD_DATA":
            d["reason"] = getattr(o, "reason", None)
            d["len"] = len(o.get_msgbuf())
        else:
            d["msgid"] = o.get_msgId()
            d["fields"] = {k: (repr(v) if isinstance(v, float) and not math.isfinite(v) else v)
                           for k, v in o.to_dict().items() if k != "mavpackettype"}
        out.append(d)
    return out


def parse(rx, data):
    try:
        return {"result": "returned", "messages": describe(rx.parse_buffer(bytes(data)))}
    except Exception as e:  # record, do not hide
        return {"result": "raised", "exception": type(e).__name__, "message": str(e)[:200]}


def heartbeat(tx):
    return tx.heartbeat_encode(mav2.MAV_TYPE_GCS, mav2.MAV_AUTOPILOT_INVALID, 0, 0, 0).pack(tx)


def rich_messages(tx, v2=True):
    """A few representative messages, including float/array/extension fields."""
    return [
        tx.heartbeat_encode(2, 3, 81, 4, 3),
        tx.param_set_encode(1, 1, b"WPNAV_SPEED", 750.5, mav2.MAV_PARAM_TYPE_REAL32),
        tx.command_long_encode(1, 1, mav2.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0),
        tx.mission_item_int_encode(1, 1, 3, mav2.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
                                   mav2.MAV_CMD_NAV_WAYPOINT, 0, 1, 0, 0, 0, 0,
                                   -353625000, 1491660000, 25.0, mav2.MAV_MISSION_TYPE_MISSION),
        tx.gps_raw_int_encode(123456789, 3, -353625000, 1491660000, 584000, 120, 150, 50, 9000, 12),
        tx.statustext_encode(mav2.MAV_SEVERITY_INFO, b"harness test"),
    ] if v2 else [
        tx.heartbeat_encode(2, 3, 81, 4, 3),
        tx.param_set_encode(1, 1, b"WPNAV_SPEED", 750.5, mav2.MAV_PARAM_TYPE_REAL32),
        tx.command_long_encode(1, 1, mav2.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0),
        tx.mission_item_int_encode(1, 1, 3, mav2.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
                                   mav2.MAV_CMD_NAV_WAYPOINT, 0, 1, 0, 0, 0, 0,
                                   -353625000, 1491660000, 25.0),
    ]


def case_roundtrip(results):
    for name, dialect in (("v2", mav2), ("v1", mav1)):
        tx, rx = link(dialect, 255, 190), link(dialect, 1, 1)
        rows = []
        for msg in rich_messages(tx, name == "v2"):
            buf = msg.pack(tx)
            got = rx.parse_buffer(buf) or []
            ok = len(got) == 1 and got[0].get_type() == msg.get_type() and \
                all(getattr(got[0], f) == getattr(msg, f) or
                    (isinstance(getattr(msg, f), float) and
                     abs(getattr(got[0], f) - getattr(msg, f)) < 1e-3)
                    for f in msg.get_fieldnames())
            rows.append({"type": msg.get_type(), "wire_len": len(buf), "magic": hex(buf[0]),
                         "match": ok, "rx_seq": got[0].get_seq() if got else None})
        results["roundtrip_" + name] = rows


def case_v2_truncation(results):
    tx, rx = link(mav2), link(mav2)
    msg = tx.command_long_encode(1, 1, 400, 0, 0, 0, 0, 0, 0, 0, 0)
    buf = msg.pack(tx)
    got = rx.parse_buffer(buf)
    results["v2_zero_payload_truncation"] = {
        "unpadded_payload_len": type(msg).unpacker.size,
        "wire_payload_len": buf[1], "wire_total": len(buf),
        "parsed": describe(got)}


def flip(buf, idx):
    b = bytearray(buf)
    b[idx] ^= 0xFF
    return b


def case_faults(results):
    f = {}
    base = heartbeat(link(mav2, 255, 190))
    for robust in (False, True):
        tag = "robust" if robust else "strict"
        f["bad_crc_" + tag] = parse(link(mav2, robust=robust), flip(base, len(base) - 1))
        f["payload_bitflip_" + tag] = parse(link(mav2, robust=robust), flip(base, 12))
        f["truncated_half_" + tag] = parse(link(mav2, robust=robust), base[: len(base) // 2])
        f["garbage_prefix_then_valid_" + tag] = parse(link(mav2, robust=robust), b"\x00\x13\x37garbage" + base)
        f["unknown_msgid_" + tag] = parse(link(mav2, robust=robust),
                                         _repack_msgid(base, 0xABCDE))
        f["length_byte_inflated_" + tag] = parse(link(mav2, robust=robust), _set_len(base, 200))
        f["length_byte_inflated_then_12_valid_" + tag] = parse(link(mav2, robust=robust),
                                                              _set_len(base, 200) + base * 12)
        f["incompat_flag_unknown_" + tag] = parse(link(mav2, robust=robust), _set_incompat(base, 0x80))
    # A truncated frame followed by its completion in a second call (stream reassembly).
    rx = link(mav2)
    first = parse(rx, base[:5])
    second = parse(rx, base[5:])
    f["split_across_two_calls"] = {"first": first, "second": second}
    # Truncated frame then a fresh valid frame: is the valid one lost?
    rx = link(mav2, robust=True)
    f["truncated_then_valid_robust"] = parse(rx, base[:8] + base)
    rx = link(mav2, robust=False)
    f["truncated_then_valid_strict"] = parse(rx, base[:8] + base)
    results["corruption"] = f


def _repack_msgid(buf, msgid):
    b = bytearray(buf)
    b[7], b[8], b[9] = msgid & 0xFF, (msgid >> 8) & 0xFF, (msgid >> 16) & 0xFF
    return b  # CRC left as-is (CRC extra unknown for this id anyway)


def _set_len(buf, n):
    b = bytearray(buf)
    b[1] = n
    return b


def _set_incompat(buf, flag):
    b = bytearray(buf)
    b[2] |= flag
    return b


def signed_link(key, sysid=1, sign=True, allow_unsigned=None):
    m = link(mav2, sysid=sysid)
    m.signing.secret_key = key
    m.signing.link_id = 0
    m.signing.timestamp = 1000
    m.signing.sign_outgoing = sign
    if allow_unsigned is not None:
        m.signing.allow_unsigned_callback = allow_unsigned
    return m


def case_signing(results):
    s = {}
    tx = signed_link(KEY_A, sysid=255)
    frame = heartbeat(tx)
    s["signed_frame_len"] = len(frame)
    s["signed_flag_set"] = bool(frame[2] & 0x01)
    s["same_key"] = parse(signed_link(KEY_A, sign=False), frame)
    s["wrong_key"] = parse(signed_link(KEY_B, sign=False), frame)
    s["wrong_key_robust"] = parse(_robust(signed_link(KEY_B, sign=False)), frame)
    s["receiver_has_no_key"] = parse(link(mav2), frame)
    unsigned = heartbeat(link(mav2, 255))
    s["unsigned_to_keyed_receiver_no_callback"] = parse(signed_link(KEY_A, sign=False), unsigned)
    s["unsigned_to_keyed_receiver_callback_false"] = parse(
        signed_link(KEY_A, sign=False, allow_unsigned=lambda m, i: False), unsigned)
    s["unsigned_to_keyed_receiver_callback_true"] = parse(
        signed_link(KEY_A, sign=False, allow_unsigned=lambda m, i: True), unsigned)
    # Replay: same signed frame twice to one receiver.
    rx = signed_link(KEY_A, sign=False)
    s["replay_first"] = parse(rx, frame)
    s["replay_second"] = parse(rx, frame)
    # Tampered signature byte.
    s["signature_byte_flipped"] = parse(signed_link(KEY_A, sign=False), flip(frame, len(frame) - 1))
    # Old timestamp: a receiver whose clock is far ahead.
    rx = signed_link(KEY_A, sign=False)
    rx.signing.timestamp = 10 ** 12
    s["stale_timestamp"] = parse(rx, frame)
    results["signing"] = s


def _robust(m):
    m.robust_parsing = True
    return m


def try_encode(fn):
    try:
        tx = link(mav2, 255)
        msg = fn(tx)
        buf = msg.pack(tx)
        back = link(mav2).parse_buffer(buf)
        return {"result": "encoded", "wire_len": len(buf), "parsed_back": describe(back)}
    except Exception as e:
        return {"result": "raised", "exception": type(e).__name__, "message": str(e)[:200]}


def case_out_of_range(results):
    r = {}
    r["uint8_300"] = try_encode(lambda t: t.heartbeat_encode(300, 3, 0, 0, 0))
    r["uint8_negative"] = try_encode(lambda t: t.heartbeat_encode(-1, 3, 0, 0, 0))
    r["int32_lat_overflow"] = try_encode(lambda t: t.mission_item_int_encode(
        1, 1, 0, 6, 16, 0, 1, 0, 0, 0, 0, 2 ** 31, 0, 10.0, 0))
    r["float_nan_param"] = try_encode(lambda t: t.param_set_encode(1, 1, b"X", float("nan"), 9))
    r["float_inf_param"] = try_encode(lambda t: t.param_set_encode(1, 1, b"X", float("inf"), 9))
    r["param_id_17_chars"] = try_encode(lambda t: t.param_set_encode(1, 1, b"ABCDEFGHIJKLMNOPQ", 1.0, 9))
    r["statustext_60_chars"] = try_encode(lambda t: t.statustext_encode(6, b"x" * 60))
    r["enum_value_not_in_enum"] = try_encode(lambda t: t.heartbeat_encode(250, 250, 0, 0, 0))
    r["float_for_int_field"] = try_encode(lambda t: t.heartbeat_encode(2.7, 3, 0, 0, 0))
    results["out_of_range_encode"] = r


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else None
    results = {"pymavlink_file": pymavlink.__file__,
               "pymavlink_version": getattr(pymavlink, "__version__", None),
               "mavlink_wire_protocol_v2": mav2.WIRE_PROTOCOL_VERSION,
               "native_ext": bool(getattr(mav2, "mvnative", None))}
    for fn in (case_roundtrip, case_v2_truncation, case_faults, case_signing, case_out_of_range):
        try:
            fn(results)
        except Exception:
            results[fn.__name__ + "_harness_error"] = traceback.format_exc()
    text = json.dumps(results, indent=1, default=str)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
