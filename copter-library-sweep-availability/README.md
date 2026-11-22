# Analog temperature input loss and recovery

The original Copter library sweep recorded 962 entries into `AP_TemperatureSensor::update()` at GDB breakpoint 47. The historical record establishes front-end execution. It does not identify an analog sensor, show a voltage, or record an input failure. The new host comparison exercises that same method with one analog driver and one controlled change in pin availability. [Raw breakpoint record](../sitl-evidence/aerial-gdb-library-sweep/copter-gdb.txt) · [Original symbol list](../sitl-evidence/aerial-gdb-library-sweep/copter-functions.txt) · [Original counts](../sitl-evidence/aerial-gdb-library-sweep/copter-hits.csv)

Both trials used pin 2, the same clock, the same voltages, and the polynomial `1 + 10 × volts`. The first sample was 21 °C at 100 ms. In the interrupted trial the fake input refused `set_pin(2)` on two subsequent updates. The driver made no voltage reads on either failed attempt. The always-present trial refreshed its reading both times. [Full observed values and call counts](observations.csv)

| Clock (ms) | Age of last accepted sample in interrupted trial | Always present | Interrupted |
|---:|---:|---|---|
| 100 | 0 ms | 21 °C | 21 °C |
| 5,099 | 4,999 ms | 31 °C | Returns cached 21 °C |
| 5,100 | 5,000 ms | 31 °C | Read returns false and leaves caller's −999 sentinel untouched. Internal storage still holds 21 °C. |
| 5,101 | 0 ms | 41 °C | Pin accepts the selection again. Read returns 41 °C. |

`verify.py` hashes the full snapshot inputs and builds eight original method definitions directly from the specified line ranges. The front end dispatches its analog driver, the analog driver checks the pin and computes temperature, and the backend timestamps the sample and checks freshness. The front-end getter controls whether a caller receives the stored value. This is a source-component test on the host. The fixture supplies the class declarations, one configured instance, a clock and an analog input. Logging is disabled, the external source mapping is None, and the single-threaded build omits locking. Sampling cadence, hardware pin selection, vehicle startup and firmware configuration are outside the measurement. [Front end, lines 377–417](../ardupilot-source/ardupilot-master/libraries/AP_TemperatureSensor/AP_TemperatureSensor.cpp) · [Analog driver, lines 81–102](../ardupilot-source/ardupilot-master/libraries/AP_TemperatureSensor/AP_TemperatureSensor_Analog.cpp) · [Backend, lines 52–55 and 74–159](../ardupilot-source/ardupilot-master/libraries/AP_TemperatureSensor/AP_TemperatureSensor_Backend.cpp) · [Host fixture](bench.cpp)

From the repository root, run `python -B copter-library-sweep-availability/verify.py`. Python 3.10 and a C++11 compiler are sufficient. The recorded capture and fresh rebuild used Clang 22.1.8 on Windows. The verifier checks the raw GDB report against the archived CSV, checks the source file hashes, compiles in a temporary directory, runs both trials, and compares all eight rows against independently specified expected values and the frozen CSV. The test opens no vehicle connection or physical peripheral. [Verifier](verify.py)
