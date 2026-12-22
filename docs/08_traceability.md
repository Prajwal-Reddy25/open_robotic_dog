# 08 — Requirements traceability

See [traceability.csv](traceability.csv) for the machine-readable matrix and [verification](06_verification.md) for evidence tiers.

| Requirement | Status | Evidence |
|---|---|---|
| R01 dual-bus actuator integration | Demonstrated | 12 model numbers in successful pose report |
| R02 manual sweep and wrap review | Demonstrated | quickcal archive and wrap analysis |
| R03 physical reference/model-angle calibration | Open | Reference return REVIEW; signs/offsets not confirmed |
| R04 taught stand/crouch endpoint acquisition | Demonstrated (candidate) | Complete pose report, 12 candidate snapshots |
| R05 offline target planning | Demonstrated (count interval only) | Plan CSVs + offline previews |
| R06 sequential posture | Demonstrated | V2 run pair |
| R07 coordinated posture | Demonstrated (supported only) | V3/V4 selected whole runs |
| R08 supported leg patterns | Demonstrated (earlier version) | Sequential all-leg sagittal/lateral/demo |
| R09 native profiled motion | Demonstrated (posture and single-leg motion) | V4 stand, V4 lift logs, native tests |
| R10 bounded fault handling | Partial | Software tests and archived stops/retries; not a safety certification |
| R11 full V4 all-leg demo | Not passed | Four aborts |
| R12 load-bearing stance/sit/walk | Not passed / not validated | Unsupported fold observation, sit rejections |
| R13 electrical qualification | Open | No measured branch current/protection evidence |
| R14 reproducible archive | Demonstrated | Hash manifest, raw logs, offline analysis and reports |
| R15 diagonal-pair coordination | Partial | Six offline tests; supported video; logged diagonal run aborted |

“Demonstrated” does not signify formal production acceptance. Current firmware, power, fixture and mechanical configuration may differ from historical runs.
