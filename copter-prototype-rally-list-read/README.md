# Prototype rally-list download

When one of two announced rally items never arrived, the prototype CLI printed `error: mission download incomplete (1 of 2 items)` and returned exit code 4. It requested the missing second item again, sent no completion acknowledgment, and preserved the operator's existing output file byte for byte. When the list count never arrived, the diagnostic contained the literal Python value `None`. [Original reader](../custom-gcs/customgcs/mission.py#L129) · [CLI file-writing path](../custom-gcs/customgcs/__main__.py#L100)

| Incoming fixture | Final CLI output | Exit code | Local file |
| --- | --- | ---: | --- |
| Count 2 and both items | `downloaded 2 items to <file>` | 0 | Two rally rows, sequences 0 and 1 |
| Count 2 and first item only | `error: mission download incomplete (1 of 2 items)` | 4 | Previous bytes retained |
| No count response | `error: mission download incomplete (0 of None items)` | 4 | Previous bytes retained |

The original simulator summary reports two rally points that downloaded equal and a vehicle-reported rally total of two. It provides the control count. The missing responses, placeholder item values, connection and accelerated clock in this comparison are local fixtures. The test ran the original command parser, read handler, timeout handling and local-file output. The injected faults exercise the prototype reader only. [Historical summary](../sitl-evidence/custom-gcs-fence-rally/fence-rally-run.txt) · [Historical comparison](../custom-gcs/integration/run_fence_rally.py#L57)

Only the complete read issued a receipt acknowledgment. The memory adapter records every outbound call and accepts only list requests, individual item requests and this acknowledgment. The verifier opens no connection. The successful case writes only the temporary local download file. No case sends vehicle commands or writes a vehicle list.

Run `python -B copter-prototype-rally-list-read/verify.py` from the repository root. The [verifier](verify.py) checks the source and archive hashes, each output and exit code, the local file contents, and the request sequence.
