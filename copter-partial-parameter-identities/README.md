# Stock Copter partial parameter lists

Mission Planner logged 12 of 1,431 parameters in each of two retained sessions. Ten names appeared in both. Each vehicle-side capture contains the same complete mapping from name to MAVLink type and numbered index, covering indices 0 through 1430. The rows below identify the partial lists from the stock receipt logs and decoded relay traffic.

| Present in | Names and numbered indices |
| --- | --- |
| Both sessions | ESC_CALIBRATION (24), CAM1_TYPE (46), CAM2_TYPE (47), RELAY1_FUNCTION (48), COMPASS_EXTERNAL (71), COMPASS_DEV_ID (84), COMPASS_DEV_ID2 (85), COMPASS_DEV_ID3 (86), BARO1_GND_PRESS (779), BARO_ALT_OFFSET (781) |
| Loading only | MOT_PWM_MIN (843), MOT_PWM_MAX (844) |
| Retry only | INS_GYR_ID (175), BARO2_GND_PRESS (784) |

In Loading, the relay forwarded 52 parameter messages. Each of the 12 names appeared with its numbered index and with index 65535 (unnumbered). Mission Planner logged all twelve by name and numbered index. The full 1,431-entry list in this session was observed on the simulator side of the relay. [Loading evidence](../gui-original-copter-param-loading/handshake/)

In Retry, the timestamped stock telemetry log contains 54 parameter messages before the recorded click and 66 through the gate-release marker. Both intervals cover the same twelve names. From release through the settled marker, 1,696 messages cover all 1,431 numbered entries. Each of the staged names retains its type and index, and its last pre-click value matches every numbered value for that name during completion. The stock release log records 1,431 received and 1,431 indices seen. The telemetry log and client-bound relay stream agree on the contents and multiplicity of all 2,094 parameter messages across the session. Their record order differs within bursts. [Retry evidence and event markers](../gui-original-copter-param-retry/connected/)

The early wire values changed for BARO1_GND_PRESS in both sessions (94502.828125 to 101325.0625), and for BARO2_GND_PRESS in Retry (94502.4765625 to 101324.9453125). The stock receipt logs print both values at lower precision. Each other staged name has one observed value in its partial interval.

These captures establish receipt, the numbered identities and the Retry completion count. They leave the in-memory value at any particular UI refresh, persistent cache contents and field-by-field rendering unverified. The separate sessions cannot establish cache continuity across runs.

Run `python -B copter-partial-parameter-identities/verify.py` from the repository root. It reads the saved relay streams, stock logs, Retry event offsets and telemetry log using the project's archived decoders. The timestamped decoder imports Pillow.
