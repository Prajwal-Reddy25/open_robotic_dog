---
title: Quick SO-101-style acquisition — OpenRoboticDog
cssclasses: [engineering-notes]
---
# M4.2A — One-session raw-count calibration acquisition

> [!NOTE]
> Historical commissioning-stage guide retained for development traceability. The current release uses the already captured evidence; for current commands, use [the motion command reference](../docs/12_motion_commands.md). Do not install older add-on archives over the released controller. Any future hardware trial requires separate verification of power, support and clearance.

> [!important] Scope
> This is a simplified operator-taught reference and range acquisition, inspired by LeRobot's SO-101 calibration flow. It does NOT certify joint limits, find hard stops, modify servo memory, enable torque, define URDF joint signs, or install active calibration. It preserves the previous guided calibration and evidence.

## Install
Extract into the existing project using `unzip -n`:
```bash
cd ~/robotics-projects/open_robotic_dog
unzip -n ~/Downloads/OpenRoboticDog_Quick_Calibration.zip
source .venv/bin/activate
python -m unittest discover -s commissioning/tests -v
```
Requires both previous packages (`commission.py`, `guided_calibration.py`) and their SDK environment. With both, 35 offline tests are expected. If code was modified locally, rerun tests and check interfaces.

## Procedure

> [!danger] Precondition
> Verify mechanical fixture (body and moving links independently supported), rated power paths, protection and accessible physical disconnect. All joints must be torque-off and in position mode. Do not rely on the robot legs to hold weight. Do not handle energized moving joints or force a resisting high-ratio gearbox. A power reset can change torque state. If support is not reliable, do not release torque or operate the wizard. Never push into mechanical stops.

If already verified torque-off, proceed. Otherwise, after verifying the physical support and power, use the prior explicitly confirmed release command:
```bash
python commissioning/guided_calibration.py --a /dev/ttyACM0 --b /dev/ttyACM1 release --ids all
```
This disables torque and can cause collapse; inspect readback and physically support each link. If either adapter is reversed, swap port options in every command. This is not a safety-rated stop.

Run one acquisition session:
```bash
python commissioning/quick_calibration.py --a /dev/ttyACM0 --b /dev/ttyACM1
```

1. The script pings all 12 servos and reads torque state and operating mode. It is read-only. Type READY only after physical preconditions are met.
2. Place the robot in a supported, unloaded approximate standing geometry once. It need not match earlier captures; settle and press Enter. Ten readings per joint are recorded. The tool rejects within-capture movement over four counts; this is a provisional screen, not manufacturer accuracy.
3. Press Enter to start continuous recording. Slowly explore the safe interior range of each joint, one axis at a time. Hold each safe endpoint for about a second to collect multiple samples. Do not force a hard stop, move a resisting geared motor, or assume independent limits are safe simultaneously.
4. Watch the live table for current, min, max and span. The default 600 s limit prevents indefinite recording; press Enter when finished. Do not leave it unattended. Ctrl+C or communication errors retain incomplete logs and do not produce a finalized candidate.
5. The tool records the exact observed extrema, and proposes inset bounds supported by at least three samples. Review the report, especially REVIEW joints. Repeat with a new run if needed, retaining the old run. Do not reduce the margin blindly.

## What gets saved

```text
commissioning/logs/quickcal_<UTC timestamp>/
  session.json       # acquisition metadata / incomplete or complete
  reference.csv      # one set of ten all-ID readings
  sweep.csv          # raw, sequentially polled frames + timestamps
  range_report.json  # only after explicit normal completion
```

Sampling is sequential across both buses; table frames are not simultaneous, real-time or synchronized motion measurements. Existing `joint_calibration.json`, `reference_angles.json` and `calibration_evidence.json` are never written.

## Calculation

All positions are 0–4095 servo counts. Scale:
$$\Delta q_\text{deg}=\frac{360}{4096}\Delta p.$$

Sorted sweep values $p_{(1)}\le\cdots\le p_{(N)}$. Raw extrema are $p_{(1)},p_{(N)}$. With $h=3$ repeated-sample support and margin $m=40$ counts:

$$p_{\text{candidate,min}}=p_{(h)}+m$$
$$p_{\text{candidate,max}}=p_{(N-h+1)}-m.$$

This filters isolated extreme samples and shrinks the observed interval. Forty counts is about 3.52° per side. These are exploratory candidate bounds, not guaranteed collision-free hard limits. The tool reports REVIEW for suspected wrap, span at least 180°, insufficient samples/coverage, unstable reference, or reference outside the shrunken interval. All reference samples must lie strictly inside the range. If a valid joint lies near the 0/4095 seam, later handle with verified wrap-aware firmware/model or mechanical indexing; do not use linear bounds blindly.

## Next gate
One stable supported standing capture is adequate for a taught raw-count reference. Candidate range acquisition does not replace independent reference repeatability verification (VT-05).
An arbitrary manual sweep cannot deduce which physical movement is the positive URDF direction, or the absolute angle in model coordinates. These fields are null. Before FK/IK hardware integration, obtain joint direction from a known physical positive rotation and the actual reference angle from CAD/URDF/measurement. Before any posture playback, review per-axis limits and validate actual multi-axis configurations, powers and supported small moves.

## Checklist
- [ ] All mapped IDs and torque-off states verified.
- [ ] Fixture and power paths approved.
- [ ] One supported standing reference captured.
- [ ] All 12 safe interior ranges explored.
- [ ] Report saved and REVIEW cases investigated.
- [ ] Model angle and direction verification planned separately.
- [ ] No active configuration overwritten.
