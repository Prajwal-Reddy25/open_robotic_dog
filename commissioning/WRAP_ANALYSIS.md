---
title: Offline encoder wrap investigation
cssclasses: [engineering-notes]
---
# M4.2B — Offline analysis of existing sweep

> [!NOTE]
> Historical commissioning-stage guide retained for development traceability. The current release uses the already captured evidence; for current commands, use [the motion command reference](../docs/12_motion_commands.md). Do not install older add-on archives over the released controller. Any future hardware trial requires separate verification of power, support and clearance.

> [!important] No resweep, no hardware commands
> The tool reads the already saved CSV files. It does NOT send joint commands, read live hardware, change EEPROM, install limits or certify the physical robot.

## Install and run

```bash
cd ~/robotics-projects/open_robotic_dog
unzip -n ~/Downloads/OpenRoboticDog_Wrap_Analysis.zip
source .venv/bin/activate
python -m unittest discover -s commissioning/tests -v
python commissioning/analyze_wrap.py --run commissioning/logs/quickcal_20261221T034341_274986Z
```

All four original files must be present in that directory: `session.json`, `reference.csv`, `sweep.csv`, `range_report.json`. The program cross-checks the measured data against the old report, including sample counts, extrema, reference counts and original margin; it never replaces the source files.

### Mathematical approach
The ST3215 single-turn encoder has 4096 counts. For successive raw readings $p_{k-1},p_k$:
$$\Delta p_k=((p_k-p_{k-1}+2048)\bmod4096)-2048.$$
For continuous slow physical motion, accumulate:
$$u_k=u_{k-1}+\Delta p_k.$$
The first increment is anchored to the taught standing count. Hence the relative coordinate is $u=0$ at the captured standing pose; this is not URDF zero. Convert to angles via $360u/4096$.

Example: 4090 → 20 is +26 counts (2.285°), not -4070 counts. 20 → 4090 is -26 counts. The reconstruction assumes no hidden half-turn or larger between samples. A step of exactly half a turn is ambiguous. A raw min/max summary cannot recover temporal order or actual span; the time series is essential.

## Review and limitations
- Record crossing counts and reconstructed min/max/span in relative counts and degrees.
- Provisional diagnostic thresholds: anchor mismatch >32 counts, wrapped step >512 counts, sampling gap >0.5 s, insufficient samples, full turn or unstable reference produce REVIEW. These are engineering screening criteria, not safety limits; even passing does not prove continuity or mechanical travel.
- If reconstructed travel is valid for review, propose a reduced no-seam raw-count interval by intersecting the observed unwrapped inset range, the original raw-count page around the standing reference (inset from 0/4095 by the original margin), and ±80° about standing (to match the earlier non-wrap <180° analysis restriction). This may be inadequate for intended posture or no interval may be available. Do not treat it as an approved safe operating range.
- A 186° observed interval is not inherently an encoder failure; review actual mechanical travel and restrict early movement to the needed region.
- The program does not define positive URDF direction or actual standing angle.
- Do not use modulo-wrapped target counts for powered motion: the physical servo's route across the seam has not been validated. If the reduced envelope is insufficient, investigate properly verified servo indexing or center-offset calibration, then repeat calibration for the new configuration.
- No active controller config is written. Hardware readiness, current and power-path verification, single-joint validation and multi-axis collision checking still apply.

## Output
`wrap_analysis.json` contains per-joint raw and unwrapped spans, crossing counts, continuity checks and possible reduced review intervals. `unwrapped_sweep.csv` records chronological relative counts. Send both (or the report) for the next gate. Outputs cannot overwrite prior analyses.

Source: [Waveshare ST3215 specifications](https://docs.waveshare.com/ST3215_Servo).
