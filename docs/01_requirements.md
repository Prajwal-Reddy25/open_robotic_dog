# 01 — System requirements

## Scope and acceptance basis

This is a hardware-actuator integration demonstrator, not a fully functional mobile quadruped. Acceptance criteria below are retrospective interpretations of the collected evidence; they were not a formally approved baseline before testing. The original draft requirements remain in [v_model/requirements.csv](v_model/requirements.csv).

| ID | Requirement | Acceptance criterion |
|---|---|---|
| R01 | Integrate twelve actuators | Distinct IDs 1–12; position/diagnostic access on two buses |
| R02 | Acquire reference and range evidence | Torque-off manual sweep for every joint, archived readings; identify seam artifacts |
| R03 | Calibrate physical model angles | Establish repeatable mechanical reference and signed model-angle mapping; not satisfied merely by count capture |
| R04 | Teach useful postures | Stable stand/crouch snapshots inside provisionally reviewed raw-count intervals |
| R05 | Validate offline commands | Planned endpoints and interpolated positions inside reviewed intervals; no hardware command |
| R06 | Demonstrate supported sequential posture motion | Each endpoint within 16 encoder counts, torque-off final state |
| R07 | Demonstrate supported synchronized motion | Completed concurrent joint-group posture transitions within 16 counts |
| R08 | Demonstrate supported leg patterns | Lift-like flexion, sagittal and lateral count patterns for each leg, return to stand geometry |
| R09 | Implement native profile control | One verified final-goal command per active joint per segment, speed and acceleration settings, telemetry |
| R10 | Handle faults | Bounded recoveries for eligible transport errors; guard stops and attempted/verified torque release; software test evidence |
| R11 | Fully validate V4 all-leg demo | Complete coordinated all-leg cycle with no guard stop and final position tolerance |
| R12 | Validate loaded locomotion, sitting, stance | Demonstrate stable ground motion and real load-bearing posture under a separate approved protocol |
| R13 | Establish electrical power headroom | Measured branch transient and steady-state currents and component/protection rating verification |
| R14 | Supply inspectable evidence | Original logs and test reports, checksums, plots, and reproducible analysis |
| R15 | Demonstrate diagonal-pair coordination | Offline exact group checks; supported observable articulation and complete fault-free recorded cycle for full acceptance |

The achieved scope includes R01–R02 and R04–R10 with qualifications, R14. R15 is partial (offline and qualitative evidence, logged abort). R03, R11–R13 are open, not waived or claimed complete. See the [traceability matrix](08_traceability.md).
