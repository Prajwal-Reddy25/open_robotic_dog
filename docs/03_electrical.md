# 03 — Electrical integration

| Component | Actual experiment |
|---|---|
| Digital actuators | 12 ST3215 12 V servos (user-reported variant) |
| USB/bus interfaces | 2 × Bus Servo Adapter (A) V1.1 |
| DC supply | Independent user-reported 12 V, 5 A AC adapters, one per bus |
| Host | Laptop, USB serial ×2 |
| External cables | 2 USB + 2 DC feeds |
| Raspberry Pi 4B / 3S LiPo | Planned, not part of the demonstrated electrical setup |

The nominal supply label is not a measured operating current. The controller can energize four HFE/KFE joints on each bus during whole-mode posture motion. HAA joints are not commanded to change materially in the taught posture transition, but moving/holding current depends on load, acceleration, friction, fixture, and torque state. Counting moving joints alone does not establish sufficient power capacity.

Telemetry voltage values in many trials were 120–123 raw units (displayed as approximately 12.0–12.3 V using the project's 0.1 V/count convention). Current and load remain **raw registers**, not validated amperes or newton-metres. The archive has no external calibrated branch-current measurement, cable-current capacity verification or documented fuse/bench current limiting. The user reported not owning a current-limited bench power supply or fuse. Consequently no loaded electrical qualification or battery design release is claimed.

The observed collapse when torque was off makes independent support an essential test boundary. Do not remove thermal limits, defeat firmware protections, or keep the unsupported hardware energized as a remedy for this prototype. If a hardware fault prevents a verified release, the operator needs a reachable physical power disconnect. The existing software is not a watchdog-certified protection system.
