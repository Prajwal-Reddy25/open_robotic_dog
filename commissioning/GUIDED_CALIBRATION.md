---
title: Guided calibration and encoder repeatability
cssclasses: [engineering-notes]
---
# M4.2 — Guided calibration

> [!NOTE]
> Historical commissioning-stage guide retained for development traceability. The current release uses the already captured evidence; for current commands, use [the motion command reference](../docs/12_motion_commands.md). Do not install older add-on archives over the released controller. Any future hardware trial requires separate verification of power, support and clearance.

> [!danger] Physical safety first
> Complete the power and mechanical support check before using any release/motion procedure. The robot's body **and every affected link** must be supported independently of actuator torque, even after disabling it. Keep the hardware disconnect available. Do not force a geared servo or push against hard stops. If an actuator cannot be repositioned gently, disconnect power and mechanically decouple/re-fixture it. Do not manually handle a robot with energized moving joints. Reconnection or brownout may change torque state; recheck all states before handling. This is not a safety-rated controller.

## What this add-on does
- Uses existing IDs and both connected adapters: IDs 1–6 on A, IDs 7–12 on B.
- Reads all 12 positions at a supported reference pose with one capture.
- Performs three independently repeated captures of 10 raw samples per pose.
- Collects two **interior** endpoints per joint (negative and positive mechanical angles relative to reference).
- Calculates rotation direction and conservative limits, preserves raw evidence.
- Exports a candidate compatible with the original commission.py only when all 12 have well-formed ranges and measured/model-consistent reference angles.
- Never sends movement, torque-enable, broadcasts or EEPROM writes. The explicitly confirmed release command sends torque-disable only.

## Installation
This is additive; do not overwrite your prior calibration or commission.py.
```bash
cd ~/robotics-projects/open_robotic_dog
unzip -n ~/Downloads/OpenRoboticDog_Guided_Calibration_VModel.zip
source .venv/bin/activate
python -m unittest discover -s commissioning/tests -v
```
The new test file requires the previous commissioning package. 12 new tests, 11 prior tests. Physical tests remain pending.

Verify which adapter is A (1–6) and B (7–12) using actual hardware; defaults below assume ACM0=A and ACM1=B, swap if yours differ. The options go BEFORE the command:
```bash
python commissioning/guided_calibration.py --a /dev/ttyACM0 --b /dev/ttyACM1 verify
```
If your IDs appear on the other adapter, reverse the path settings.

## Diagnose the drift
For a stationary fixture pose use the original read-only utility, without touching or moving the leg:
```bash
python commissioning/commission.py --port /dev/ttyACM0 status --ids 1 --samples 30 --interval 0.3 --csv commissioning/logs/id1_stationary.csv
```
Mark the horn and linkage relative to the servo housing. A fixed shaft with changing counts suggests a sensor/firmware/readout issue; movement of a mark despite the same foot location suggests mechanical play or slip. Compare from the same approach direction and then opposite directions. A hard-stop contact is not a precise reference. Do not press on the printed stop.

Only after verifying support and power, release all 12 on their connected buses, in one operation:
```bash
python commissioning/guided_calibration.py --a /dev/ttyACM0 --b /dev/ttyACM1 release --ids all
```
The script requires RELEASE confirmation, writes individual torque-disable commands, reads state after each write, and records each acknowledged release. If any release fails, stop and use safe physical disconnect; some previous joints may have been released while others remain enabled. Do not proceed. No torque enable command exists in this add-on.
```bash
python commissioning/guided_calibration.py diagnose --ids 1
```
The default assumes ACM0=A; add explicit --a and --b flags if necessary every time. For each of three trials reapproach an interior mark gently, release hand pressure and let it settle. Each capture records 10 count samples. A proposed screening threshold is <=4 counts spread within a capture and <=8 counts spread among trial medians. These are engineering screening criteria, not sensor specifications or certification. Investigate monotone drift even when under the thresholds. If wrapping near count 0, do not compute linear statistics over the discontinuity; the wizard rejects suspected wraps.

## Batch reference capture
Use a reproducible support jig for unloaded standing geometry. If the joints are not at known URDF angles, the initial reference is merely a pose, not a model zero.
```bash
python commissioning/guided_calibration.py reference --ids all
```
Three repetitions (10 reads of each selected servo per repetition) save the counts without manual entry. Use a fixed mechanical fixture/marks so the same joint angles are recovered across repeats. If a joint has standing reference near one end of its usable interval, capture a separate interior reference for it:
```bash
python commissioning/guided_calibration.py reference --ids 1
```
Re-recording a reference invalidates its prior range, and evidence history is preserved.

## Record joint ranges
For each joint, the reference must lie strictly inside both safe endpoints. Hold adjacent axes at known, supported, collision-free positions. Determine the physical positive direction from the existing URDF joint axis (right-hand rule), not the raw count. Move from reference to a safe negative displacement and then a safe positive displacement, well clear of hard stops, cable strain and link collision; repeat three times. No powered movement is commanded. You do not need to type counts or disconnect/reconnect motors.
```bash
python commissioning/guided_calibration.py limits --id 1
# Repeat for IDs 2..12:
python commissioning/guided_calibration.py limits --id 2
```
Do not automate a powered sweep to find mechanical stops. If a narrow joint range cannot accommodate the conservative margin, review fixture, geometry and safe ranges before changing margin. The default 40 counts is ~3.52° of extra software margin at each measured endpoint, not a proof of safety.

### Equations

$$q=q_{\mathrm{ref}}+s\frac{2\pi}{4096}(p-p_{\mathrm{ref}})$$

Where $q$ is joint angle in radians, $p$ encoder counts and $s\in\{-1,1\}$ direction. Sign is inferred from which raw endpoint corresponds to positive physical rotation. The wizard accepts only clearly separated, non-wrapping intervals smaller than 180° for compatibility with the earlier controller.

Compute median of each 10-reading capture and median of repeat medians for the reference. For the raw lower endpoint choose the largest of ALL repeated endpoint samples; for the raw upper endpoint choose the smallest. With extra margin $m$ in counts:

$$p_{\min,\mathrm{candidate}}=\max(p_{\mathrm{low,samples}})+m$$
$$p_{\max,\mathrm{candidate}}=\min(p_{\mathrm{high,samples}})-m$$

This conservatively shrinks the observed interval. A single-axis range is not proof of multi-axis collision-free motion; simultaneous leg trajectories must be checked against the geometry separately.

## Review and export

```bash
python commissioning/guided_calibration.py report
```

The report shows candidate ranges, direction and repeat spreads. It is not physical validation. All samples are stored in `commissioning/calibration_evidence.json`. A partial run stopped mid-capture must be repeated; events save when a complete command/capture completes (release writes individually recorded).

Edit `commissioning/reference_angles.json` and replace null values with actual physical joint reference angles in **degrees**, with source notes (URDF pose name plus measurement method, or measured CAD/protractor reference). The default file intentionally contains no assumed 0° values. If unsure, keep unknown angles null and do not export. The normal standing pose is not automatically all zero.

```bash
python commissioning/guided_calibration.py export
```
A new `commissioning/joint_calibration_candidate.json` is created only if 12/12 data sets are valid and all references have finite model-consistent angles and source labels supplied by the operator. No active config is overwritten. Review candidate and evidence before installing it; backup existing configuration. Do not run loaded motions based on this evidence alone. The subsequent M4.3 physical tests require safe power path, model-specific feedback thresholds and one-joint validation.

## Mastery/checklist
- [ ] All ports mapped correctly.
- [ ] Support fixture and power protection checked.
- [ ] ID 1 stationary and return-to-mark results compared; cumulative drift investigated.
- [ ] Reference captured; all repeats evaluated.
- [ ] Conservative interior endpoints captured; all repeatability screening criteria satisfied.
- [ ] Signs verified against URDF (including mirrored legs).
- [ ] Reference angles independently established.
- [ ] Candidate config and raw evidence reviewed.
- [ ] Physical low-amplitude tests, not automatic hard-stop sweep, planned.

See docs/v_model/ for requirements, verification procedures, traceability and risk register.
