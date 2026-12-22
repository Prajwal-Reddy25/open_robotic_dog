# Experimental diagonal gait rehearsal

This extension uses the V4 motion engine. The released controller also uses paired posture grouping to diagonal correspondences: (1,10), (2,11), (3,12), (4,7), (5,8), (6,9). These groups move corresponding single joints; the diagonal gait CLI separately merges two hip/knee joints per leg. Thermal and firmware limits remain unchanged.

## Grouping

- Pair FL + RR: HFE/KFE IDs 2, 3, 11, 12.
- Pair FR + RL: HFE/KFE IDs 5, 6, 8, 9.

`lift` merges corresponding flex and return waypoints; `sagittal` also merges the existing sagittal A/B and center waypoints. The existing engine arms each complete group, dispatches all goal writes, then polls the group before releasing torque. The HAA targets stay neutral. Stationary joints are excluded from active motion, so sagittal phases may move just two HFE joints. Recovery to stand is intentionally sequential. Native goal writes are serial, not atomically simultaneous.

## Offline preview

The diagonal-motion implementation is included in the repository. Activate the existing virtual environment.

```bash
python commissioning/diagonal_gait.py lift --pair all --amplitude 1 --speed 3
python commissioning/diagonal_gait.py sagittal --pair all --amplitude 1 --speed 3
python commissioning/diagonal_gait.py lift --pair fl_rr --amplitude 1 --speed 3
python tests/test_diagonal_gait.py
python tests/test_native_motion.py
```

All preview commands are offline, without `--execute`. They use the existing taught stand/crouch count ranges.

> [!WARNING]
> This implementation has not passed a full hardware validation. Do not execute it on the previously reported unqualified setup. Two active actuators per branch can exceed a 5 A adapter's rating at simultaneous stall (2 × 2.7 A for the 12 V ST3215 variant). Independently verify external branch current limiting and peak-current headroom, physical cutoff, independent body and link support, swept-path clearance, valid port mapping and resolution of thermal/communication faults before any new powered trial. Source: [ST3215 specification](https://docs.waveshare.com/ST3215_Servo) and [adapter FAQ](https://docs.waveshare.com/Bus_Servo_Adapter_A/FAQ).

Conditional syntax for a future independently qualified supported hardware session (not a release requirement): `python commissioning/diagonal_gait.py lift --pair all --amplitude 1 --speed 3 --execute`. Powered execution is limited to amplitude 1, speeds 1–3, one cycle; the V4 safety gates remain in force. No support removal. This is a joint-space rehearsal, not a loaded trot, and not a foot trajectory or dynamic balance controller.

## Verification

- 324 combinations of offline plan checks (2 actions, 3 pair selections, 3 amplitudes, 3 cycle counts, 6 profiles).
- Six diagonal-motion tests pass, including exact diagonal groups, four concurrently energized simulated actuators with a maximum of two per simulated branch, return to stand, interrupted recovery and thermal fault release.
- The 13 existing V4 motion tests pass unchanged.
- Final review: all 97 offline tests passed. A hardware log records four native goals for FL+RR and then an ID 3 temperature-50 abort, followed by torque-off verification. See [raw compressed log](../evidence/telemetry/diagonal_lift_all_20261222T030625_669739Z.jsonl.gz). The [video](../media/videos/diagonal_pair_motion.mp4) shows supported diagonal articulation but cannot be matched to that run. No calibrated foot trajectory, full fault-free diagonal hardware cycle or quantitative synchronization measurement is established.
