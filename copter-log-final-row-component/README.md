# Copter log final MAG row

The released `MissionPlanner.Utilities.dll` indexed 140,848 entries in the retained Copter simulator download. Its two `DFLogBuffer` indexers returned the final MAG entry at index 140847. The formatted string and typed record both reported `I=2`, `Health=1` and `S=0`. The preceding complete entry at index 140846 reported `I=1` and `S=87849846`.

The archive ends 31 bytes into a 35-byte MAG record. The in-file FMT schema places the four-byte unsigned `S` field last, so the final record contains none of its bytes. The released buffer returned a zero for that absent field. The pinned decoder allocates a zero-initialized payload array and does not use the return value of its stream read to reject a short payload. This agrees with the observed result for this file.

The first harness run retrieved the preceding formatted row, then stopped when it looked for `DFItem.raw` as a field. The corrected run accessed the public property and completed all four reads. The first source snapshot and transcript are retained in `run1/`.

This directly tests the released buffer component. The stock scan independently counted the partial header, but the stock grid's final row and any visible warning remain unverified. The input comes from the archived simulator, and the probe opens it read-only.

Run `python copter-log-final-row-component/verify.py` from the repository root to check the release and input hashes, FMT field placement, raw bytes and recorded values. Compile `Probe.cs` with the .NET Framework compiler and pass the portable release directory and the retained `sitl-evidence/nonempty-log-probe/downloaded.bin` to repeat the read.
