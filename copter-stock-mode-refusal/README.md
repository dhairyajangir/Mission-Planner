# Stock Copter mode refusal feedback

The stock Mission Planner 1.3.83 **Loiter** button on Flight Data's Actions tab sent one `DO_SET_MODE` and two legacy `SET_MODE` frames, each requesting custom mode 5. After a synthetic `FAILED` acknowledgment, the four-second sample still showed **Stabilize** and no refusal dialog or mode-failure HUD text. [Actions tab](actions.png) · [ACK-only frame](failed-ack.png)

The relay inserted a separate warning-severity `STATUSTEXT` 48.037 seconds after the ACK. **Mode change to LOITER failed** appeared in yellow on the HUD and as an entry in Messages. In the later sample, the text had cleared from the HUD and remained in Messages. The HUD still reported **Stabilize** and **DISARMED**. The screenshots record sampled states. They do not measure the exact duration of the alert. [Warning](warning.png) · [Later frame](warning-cleared.png) · [Screen actions](observation.log) · [Relay events](relay-events.jsonl)

The private relay withheld all three mode frames from the disposable simulator. It added only the ACK and warning packets to the downlink. The stock TLOG contains both packets, and all 177 live vehicle heartbeats showed disarmed Stabilize. The warning text was supplied by the test. This run did not exercise the simulator's own mode acceptance or refusal logic. Startup used Mono with plugins disabled, and all 1,317 release files matched the portable archive. [Stock TLOG](vehicle-1.tlog.gz) · [Release comparison](archive-comparison.json)

Run `python -B copter-stock-mode-refusal/verify.py` from the repository root to verify the frame bytes, timing, release provenance and screen hashes. [Verifier](verify.py)
