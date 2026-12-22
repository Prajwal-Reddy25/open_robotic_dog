# Stand / crouch / sit controller — M4.3–M4.4

> [!NOTE]
> Historical commissioning-stage guide retained for development traceability. The current release uses the already captured evidence; for current commands, use [the motion command reference](../docs/12_motion_commands.md). Do not install older add-on archives over the released controller. Any future hardware trial requires separate verification of power, support and clearance.

Additive package. Requires the existing commission.py, guided_calibration.py,
quick_calibration.py and teach_poses.py. Run from the project directory.
The defaults refer to the successful second teach-pose acquisition (042751),
not the earlier failed run (041237). No calibration file or EEPROM is changed.

## Immediately usable: list, plan, teach

```bash
python commissioning/pose_controller.py list
python commissioning/pose_controller.py plan --from stand --to crouch --output commissioning/logs/stand_crouch_plan.csv
python commissioning/pose_controller.py plan --from crouch --to stand --output commissioning/logs/crouch_stand_plan.csv
```

With a verified protected supply, independent support of the body and every moving
link, all joints torque-off and a reachable physical disconnect:

```bash
python commissioning/pose_controller.py teach-sit
python commissioning/pose_controller.py plan --from stand --to sit --output commissioning/logs/stand_sit_plan.csv
python commissioning/pose_controller.py plan --from sit --to stand --output commissioning/logs/sit_stand_plan.csv
```

The sitting pose must be measured, not inferred from crouch. If its samples fail,
leave the failed file intact and use a new --sit path before the subcommand. Do
not widen joint limits to fit the pose. Use --wrap and --report before subcommands
to override source paths, and --sit before subcommands when using a different sit
capture. Existing output files are never overwritten.

## Future supported hardware trial — currently NOT released

The six-servo power branch is limited by the actual weakest power-path component;
the 5 A adapter rating is not a current limiter. The single-joint reverse test
failed and current feedback has not been validated. Do not execute coordinated
motion until individual bidirectional actuation, electrical protection and external
current monitoring, branch peak current, physical disconnect, supported pose and
continuous-path review, and register interpretation have been verified and documented.

For each exact transition, create an unapproved gate:
```bash
python commissioning/pose_controller.py review --from crouch --to stand --duration 30 --output commissioning/logs/crouch_stand_release.json
```
Every gate begins false. Real verification records are required for each entry.
Record the reviewing person and evidence file paths only after each test is passed.
Paths in the release document are relative to that document unless absolute.
The release is bound to the exact motion and source digests.
It is administrative, not an independent hardware safety system.

Only after genuine release, a supported unloaded trial can use:
```bash
python commissioning/pose_controller.py move --from crouch --to stand --duration 30 --approval commissioning/logs/crouch_stand_release.json --output commissioning/logs/crouch_stand_hardware.jsonl
```

Never use this code for self-supported standing or sitting, walking, or loaded
operation. Mechanical support must remain throughout including torque release.
The controller requires the actual start near the reviewed start, seeds current
position goals before torque enable, checks configured firmware angle limits,
monitors sampled position/voltage/temperature/current/duty/fault feedback, and
attempts torque-off on normal completion, fault or interrupt. Physical disconnect
remains mandatory because serial communication or the computer can fail. The
reported motor-phase current is not the measured branch supply current. No tested
loaded-stability controller or independent hardware watchdog is included.

Provisional supported trial constraints: 30 s minimum, 10 Hz, max 6 count target
step, 8 count initial/final tolerance, 40 count following-error guard, 11.5–12.6 V,
temperature below 45 C, raw motor phase-current magnitude below 100 and reported
drive duty below 20%. These are experimental abort settings, not validated safe
limits; they may reject the motion. If rejected, stop and investigate rather
than increasing limits. The software is not real-time, and sequential writes
are not atomic.

## Offline verification

```bash
python -m unittest discover -s commissioning/tests -p 'test_pose_controller.py' -v
```

Tests validate data integrity, trajectory interpolation, evidence gating, feedback
decoding, and cleanup attempts. Tests use synthetic data, not physical hardware.
Source pose evidence must come from the user's actual completed acquisition.
