# Release IL behind the Copter fence upload retry

The shipped Mission Planner 1.3.83 library accepts both request IDs during the count handshake. Its integer-item loop checks for `MISSION_ACK` (47) and legacy `MISSION_REQUEST` (40). A different ID branches back to the retry loop. The release allows ten retries after the initial item send, with a check at 450 ms. This accounts for the captured eleven item-zero sends when the private relay returned `MISSION_REQUEST_INT` (51) as the next-item reply. Legacy next-item replies let the second stock case send all four integer items before the synthetic denial. [Stock comparison](../copter-stock-fence-refusal/README.md)

| Step | Release state machine | Instruction evidence |
| --- | --- | --- |
| Select upload sequence | `mav_mission.upload` MoveNext, `0x06000916` | The call at IL_011c sets the count before the call at IL_0221 sends an item. |
| Send count | `setWPTotalAsync` MoveNext, `0x0600081a` | Comparisons at IL_01b4, IL_0394 and IL_0574 use 40, 51 and 47. |
| Choose item representation | `setWPAsync` MoveNext, `0x06000810` | The integer overload is called at IL_016f. |
| Await an integer item's response | `setWPAsync(mavlink_mission_item_int_t)` MoveNext, `0x06000814` | IL_0182 checks 47 and IL_0369 checks 40. The other-ID branch at IL_036b returns to IL_0077. |

For an ordinary fence item, the matching ACK branch stores the proposed item in the in-process `fencepoints` dictionary at IL_02f6 before reading the ACK result at IL_0358. The higher-level uploader then handles that result. This is a property of the compiled path. The stock capture did not inspect the dictionary. The independent read verified the live simulator still held 25 m, while the local grid retained the 35 m edit. [Integer-item IL](release-il.txt#L1506) · [Grid after denial](../copter-stock-fence-refusal/independent.png) · [Independent read](../copter-stock-fence-refusal/independent.bin)

The extractor read only two members from the pinned portable ZIP. Mono.Cecil followed each wrapper's async metadata to its `MoveNext` body. Packet IDs came from the shipped MAVLink enum. The verifier matches method tokens and call offsets to the existing REA index and reruns the stock packet checks. Add `--archive` with the original ZIP path to compare fresh IL instruction for instruction using PowerShell 7 and the repository's Mono.Cecil DLL. [Extractor](inspect.ps1) · [Full IL](release-il.txt) · [Verifier](verify.py)
