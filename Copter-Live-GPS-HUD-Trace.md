# Live stock Copter HUD during simulated GPS loss

Mission Planner 1.3.83 displayed `GPS: rtk Fixed`, `GPS: No Fix`, then `GPS: rtk Fixed` while connected to one disarmed Copter quad on private loopback. Each screenshot was bracketed by two stock-link GPS messages with the corresponding fix types 6, 1, and 6. The connection stayed open and the HUD showed Stabilize throughout the three samples. [Baseline](copter-live-gps-hud/baseline.png) · [Loss](copter-live-gps-hud/loss.png) · [Recovery](copter-live-gps-hud/recovery.png)

A separate controller changed only the simulator's GPS input, then restored it. Its wire trace recorded `SIM_GPS1_ENABLE` at 1, 0, and 1. All 75 vehicle heartbeats in the stock session were disarmed and reported the same mode. This run covers the contemporaneous HUD readout during a short, stationary outage. The separate airborne outage and failsafe findings come from the archived study. [Wire and verification detail](copter-live-gps-hud/README.md)
