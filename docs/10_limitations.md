# 10 — Limitations and future work

> [!IMPORTANT]
> This project can close as a successful actuator-integration/prototype investigation, not as a working autonomous quadruped. Do not attempt to convert a supported demonstration into an unsupported one simply by bypassing guards or retaining torque.

- Twelve servo endpoints and selected coordinated patterns were achieved; actual body balancing and ground reaction forces were not controlled.
- Taught standing is a geometry, not a self-supporting stance. Sitting did not pass pose review.
- Walking and sideways walking are not established; only sagittal and lateral joint-space patterns were recorded.
- V4 native profile made selected transitions faster but full all-leg demos did not complete.
- Temperature anomalies, following and communication errors remain unresolved. No durability or fault-rate claim.
- Count-space intervals are conservative review candidates but not calibrated mechanical/collision boundaries.
- External power current/protection margins and loaded duty cycle remain unqualified; no battery or Raspberry Pi deployment.
- No synchronized camera, IMU, force sensing or full dynamic model in this physical project.
- Two supported videos are included, without timestamp alignment to the logs; they do not establish loaded motion or quantified synchronization.
- Archived tests do not all have independent proof of support; some later trials were unsupported according to the operator. Run-specific physical conditions are not known beyond user-reported representative supported tests.
- Git history preserves the published baseline; source revisions are not individually matched to earlier hardware-run logs.

A future, separate simulation project could study full kinematics, inverse kinematics, body stability, foot paths, dynamics, contact and closed-loop/RL control. Simulation outcomes must not be presented as validation of this physical prototype. A future loaded hardware design would require a separately qualified mechanical/electrical/control system, not just faster motion. The present user intends to reuse the actuators in SO-101 arms; this project can be archived without further hardware trials.
