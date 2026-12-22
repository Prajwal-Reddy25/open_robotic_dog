# Supported teach-pose feasibility (M4.2B)

> [!NOTE]
> Historical commissioning-stage guide retained for development traceability. The current release uses the already captured evidence; for current commands, use [the motion command reference](../docs/12_motion_commands.md). Do not install older add-on archives over the released controller. Any future hardware trial requires separate verification of power, support and clearance.

This additive tool uses the existing commission.py, guided_calibration.py and
quick_calibration.py. It sends read requests only. It never writes active
calibration, motor commands, torque registers, or EEPROM.

From the project directory:

```bash
python commissioning/teach_poses.py --wrap commissioning/logs/quickcal_20261221T034341_274986Z/wrap_analysis.json --check-only
python commissioning/teach_poses.py --wrap commissioning/logs/quickcal_20261221T034341_274986Z/wrap_analysis.json
```

Before touching any joint, positively establish torque-off, independent support
of the body and all movable links, a verified protected supply and reachable
physical disconnect. Never force hard stops or back-drive resisting gears.
Do not enable torque or transfer weight to the servos in this procedure.

1. With the robot unloaded and supported, teach a standing geometry.
2. With support adjusted, teach a shallow crouch only.
3. Return to the same standing geometry, ideally using the same rigid fixture.
4. Save the report. If any snapshot fails, do not force the pose; stop and
   review the evidence. The reported limits are candidates, not safe limits.

Every snapshot contains 10 12-joint frames. Candidate criteria: every sample
inside the reduced no-seam interval with an additional 40-count provisional
target reserve, and within-capture spread at most 4 counts. Standing return
repeatability is reported separately (8-count provisional threshold).
A return mismatch may simply indicate a different physical pose.

The captured standing count need not be the same as the original taught
reference. Keep both; do not overwrite raw evidence. The angle reported is
encoder-relative only, not a signed URDF joint angle. Snapshot feasibility
does not establish collision-free continuous motion, dynamic stability,
load capacity, power capacity, or physical safety.

Evidence: commissioning/logs/teachposes_*/pose_report.json. Includes original
wrap-report SHA-256, snapshots, raw counts, evaluated criteria, model IDs,
ports and uncertainty flags. Existing configuration is not modified.

Run offline tests:
```bash
python -m unittest discover -s commissioning/tests -p 'test_teach_poses.py' -v
```
