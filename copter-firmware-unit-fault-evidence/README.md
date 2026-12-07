# Pre-epoch UTC dates in the shared AP_RTC library

ArduPilot's stock `AP_RTC.pre_epoch_rejected` test submits three dates that cannot be represented as unsigned seconds since the Unix epoch. It expects zero in all three cases. It also submits the epoch itself, which returns zero, and one second later, which returns one. A zero return alone therefore does not distinguish rejection from the valid epoch. The test supplies no clock source and changes no clock setting. It passes fields to the calendar conversion function. [Test assertions](../ardupilot-source/ardupilot-master/libraries/AP_RTC/tests/test_rtc.cpp#L200) · [Conversion guard](../ardupilot-source/ardupilot-master/libraries/AP_RTC/AP_RTC.cpp#L165)

| UTC input | Expected unsigned seconds |
| --- | ---: |
| 1969-12-31 23:59:59 | 0 |
| 1900-01-01 00:00:00 | 0 |
| 0001-01-01 00:00:00 | 0 |
| 1970-01-01 00:00:00 | 0 |
| 1970-01-01 00:00:01 | 1 |

The companion `date_field_conversions` test checks seven valid inputs in both directions. They include the 2000 leap day at 951,825,600 seconds, the value 2,147,483,648 seconds in 2038 and the largest 32-bit unsigned value in 2106. It checks the weekday as well as the date and time. Google Test reports a pass per named test. The expected values above come from the assertions that passed. [Valid control cases](../ardupilot-source/ardupilot-master/libraries/AP_RTC/tests/test_rtc.cpp#L109)

**Original Linux-board suite.** On 9 November the build compiled the RTC test source and linked `build/linux/tests/test_rtc`. The run log names both selected tests and reports all ten RTC tests passed. Across the full suite all 70 binaries exited zero. The archived Linux suite does not include a hash for its RTC executable. [Build transcript](../sitl-evidence/unit-tests/build.log.gz) · [RTC test output](../sitl-evidence/unit-tests/logs/test_rtc.log) · [Suite results](../sitl-evidence/unit-tests/results.csv)

**Hash-identified replay.** On 22 November the existing SITL-board unit-test executable ran just those two named tests in a network-isolated Linux namespace. Both passed. No simulator or vehicle process ran. The ELF SHA-256 was `490bb3428162812b018c2e659380505c7dd75d9c07dc192bf149587590272218`. Independent reads of two retained TAR members matched that digest and the ELF build ID. Both contained the compiled assertion expressions for the five boundary and invalid cases. The RTC implementation and test source beside this build matched the project snapshot byte for byte. This hash identifies the separate filtered replay. [Replay output](replay.log) · [Build identity and source hashes](build-and-run.json) · [Archived ELF identities](archived-binary-members.json) · [Source archive provenance](../ardupilot-source/archive-provenance.json)

For `ledger:ardupilot-unit-tests`, the deliberately invalid date inputs and matched valid controls support L3+fault for this shared-library case. The evidence covers the return value of this pure conversion, with no claim about a Copter clock source, hardware clock, real-time synchronization or other tests' handling of faults.

Run `python -B copter-firmware-unit-fault-evidence/verify.py` from the repository root to check the retained source, historical output and replay record. Optionally pass paths to `home-sync.tar` and `ubuntu-2026-11-08.tar` to verify the original archived ELF bytes and embedded assertion expressions. [Verifier](verify.py) · [Filtered replay script](replay.py)
