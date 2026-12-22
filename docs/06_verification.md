# 06 — Verification and validation

## Evidence tiers

- **Offline software tests:** automated mock/logic tests and offline previews; no physical validation.
- **Recorded hardware-run results:** encoder endpoint, guard and torque-state reports. Operator setup flags are self-attested, not independent evidence of fixture use.
- **Operator observations:** qualitative reports without a matched telemetry record.
- **Unperformed:** load-bearing stance and walking, external power-capacity and thermal qualification.

The original V4 native-motion test report contains 13 passing tests (0.558 s), from the user’s Python 3.12.3 environment. See [original report](../evidence/test_reports/native_motion_test.txt). On the packaging host, all 13 native-motion tests and all 78 commissioning tests passed; the posture and gait offline previews also passed. Synthetic fault messages in the commissioning test output are intentional mock-test scenarios, not additional hardware experiments. The final submitted source passed an additional re-run of 78 commissioning, 13 V4 and 6 diagonal tests (97 total). The [final test report](../evidence/test_reports/final_offline_tests.txt) records this run. The historical V3 test is preserved outside the active test directory because V4 changed the implementation.

| Test | Result basis |
|---|---|
| Read IDs 1–12 | User-reported dual-bus status output and taught-pose model responses |
| Manual sweep + offline wrap | Source samples, wrap report and reduced count envelopes |
| Teach pose | Candidate stand/crouch snapshots; standing repeatability REVIEW |
| Offline plan | 301 points, 30 s at 10 Hz; maximum step 4 counts in supplied plan output |
| Sequential stand/crouch | Selected V2 runs, max error 6/7 counts |
| Paired and whole transitions | Selected recorded runs within 16 counts |
| Sequential lift/sagittal/lateral/demo | Selected successful supported runs; no foot-contact validation |
| Native profiles | V4 representative full standing transition; native endpoint commands recorded |
| Fault handling | Native-motion mock tests; historical communication and thermal stops |
| Diagonal-pair motion | Offline tests passed; visual supported articulation; recorded hardware trial aborted at temperature guard |
| Loaded validation | NOT PASSED: user observation of collapse after torque release |
| Sit | REVIEW: rejected candidate poses |
| V4 full coordinated demo | NOT PASSED: all four recorded V4 demos aborted |

The [traceability matrix](08_traceability.md) maps requirements to original evidence. Run count is not a reliability percentage: durations, profiles, initial positions and conditions differ, and some completed runs do not issue movement commands.
