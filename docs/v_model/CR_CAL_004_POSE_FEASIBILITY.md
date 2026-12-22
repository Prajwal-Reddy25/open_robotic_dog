# Proposed change record CR-CAL-004 — Reduced-range pose feasibility

## Motivation and evidence
Quick calibration acquired 3,007 sweep frames for 12 joints; wrap analysis
reconstructed all 12 diagnostic ranges. The reduced count envelopes are
review candidates only. Preserve original acquisition and wrap report.

## Verification method
- CAL-P01: source report must match all 12 joint IDs/names and consistent,
  non-wrapping envelopes. Offline tests.
- CAL-P02: read-only teach stand, shallow crouch and returned stand, verifying
  torque-off and position mode in every captured frame. Physical evidence.
- CAL-P03: 10 samples per snapshot; all within provisional inner reserve
  (40 counts additional to wrap review envelope); stationary spread <=4.
- CAL-P04: measure repeatability across the stand and returned stand
  (temporary 8-count threshold). Report separately.
- CAL-P05: source SHA-256 and raw snapshots retained without configuration
  changes; no servo writes implemented in this tool.

## Gate status on delivery
Offline software verification: see test output. Physical execution pending.
No claim of validated travel limits, collision-free paths, powered movement,
model angle calibration, current budget or loaded locomotion.

## Next gate
Review measured poses, independently verify signs and reference angles if
using an IK controller, verify electrical and mechanical prerequisites, then
perform guarded supported isolated-axis actuation before integration.
