#!/usr/bin/env python3
"""Bounded pydronecan transfer encode/decode harness with fault injection.

Uses the ArduPilot snapshot's modules/DroneCAN/pydronecan (08cda37) with DSDL
(04e0e81) on PYTHONPATH. Frames are passed in memory; no CAN interface is opened.
    PYTHONPATH=<pydronecan> python research-tools/org-pydronecan-harness.py out.json
"""
import json
import sys

import dronecan
from dronecan import transport


def frames_for(msg, tid=5, src=10):
    t = transport.Transfer(transfer_id=tid, source_node_id=src, payload=msg)
    return t.to_frames()


def decode(frames):
    mgr = transport.TransferManager()
    done = None
    for f in frames:
        r = mgr.receive_frame(f)
        if r is not None:
            done = r
    if done is None:
        return {"result": "no_complete_transfer", "pending_keys": len(mgr.active_transfers)}
    t = transport.Transfer()
    try:
        t.from_frames(done)
        return {"result": "decoded", "type": dronecan.get_dronecan_data_type(t.payload).full_name,
                "payload": dronecan.to_yaml(t.payload)[:300]}
    except Exception as e:
        return {"result": "raised", "exception": type(e).__name__, "message": str(e)[:200]}


def mutate(frames, idx, byte, mask):
    out = [transport.Frame(f.message_id, bytearray(f.bytes), canfd=f.canfd) for f in frames]
    out[idx].bytes[byte] ^= mask
    return out


def main():
    r = {"dronecan_file": dronecan.__file__}
    ns = dronecan.uavcan.protocol.NodeStatus(uptime_sec=1234, health=0, mode=0, vendor_specific_status_code=7)
    ms = dronecan.uavcan.equipment.esc.RawCommand(cmd=[100, 200, -300, 8191])
    single = frames_for(ns)
    multi = frames_for(dronecan.uavcan.protocol.debug.LogMessage(
        source="harness", text="multi-frame transfer for fault injection"))
    r["single_frames"] = len(single)
    r["multi_frames"] = len(multi)
    r["single_ok"] = decode(single)
    r["multi_ok"] = decode(multi)
    r["esc_rawcommand_ok"] = decode(frames_for(ms))
    r["multi_payload_bitflip"] = decode(mutate(multi, 1, 0, 0x01))
    r["multi_crc_bitflip"] = decode(mutate(multi, 0, 0, 0x01))
    r["multi_drop_middle"] = decode(multi[:1] + multi[2:])
    r["multi_drop_last"] = decode(multi[:-1])
    r["multi_duplicate_middle"] = decode(multi[:2] + multi[1:])
    r["multi_toggle_flip"] = decode(mutate(multi, 1, len(multi[1].bytes) - 1, 0x20))
    r["single_payload_bitflip"] = decode(mutate(single, 0, 0, 0x01))
    r["single_truncated_tail_only"] = decode([transport.Frame(single[0].message_id, bytearray(single[0].bytes[-1:]))])
    r["unknown_data_type_id"] = decode([transport.Frame((single[0].message_id & ~(0xFFFF << 8)) | (12345 << 8),
                                                         bytearray(single[0].bytes))])
    try:
        bad = dronecan.uavcan.equipment.esc.RawCommand(cmd=[99999])
        r["out_of_range_int14_encode"] = decode(frames_for(bad))
    except Exception as e:
        r["out_of_range_int14_encode"] = {"result": "raised", "exception": type(e).__name__, "message": str(e)[:200]}
    text = json.dumps(r, indent=1, default=str)
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
