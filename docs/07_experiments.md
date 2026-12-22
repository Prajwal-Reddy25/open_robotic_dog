# 07 — Experimental results

All 100 hardware-run JSONL records delivered by the user are included as gzip-compressed originals and verified against uncompressed SHA-256 digests. The analysis categorizes program-recorded outcomes, not independent safety/locomotion validation.

The archive contains 56 completed, 43 aborted and 1 other (a recorded out-of-tolerance result). V4 posture: 22 completed and 13 aborted; V4 gait: 3 completed and 5 aborted; diagonal lift: one aborted. Two V4 posture completions contain no recorded native-goal event. These are counts of recorded program outcomes, not a standardized reliability experiment.

![Recorded outcomes](../evidence/plots/run_outcomes.png)

| Selected recorded trial | Elapsed from prearm to outcome (s) | Max endpoint error (counts) |
|---|---:|---:|
| Sequential V2 crouch | 47.027 | 7 |
| Sequential V2 stand | 46.776 | 6 |
| Earlier paired crouch | 124.175 | 11 |
| Earlier all-leg sagittal | 183.603 | 6 |
| Earlier all-leg lateral | 179.922 | 10 |
| Earlier all-leg combined demo | 255.702 | 10 |
| V3 whole crouch | 12.023 | 11 |
| V3 whole stand | 11.941 | 9 |
| V4 whole stand | 4.534 | 6 |
| V4 whole crouch (near target start) | 2.429 | 9 |
| V4 coordinated demo (interrupted) | 33.282 | — |

The V3 and V4 selected standing trials begin near the taught crouch and end near the taught stand. For these two runs, the elapsed time ratio is 11.941 / 4.534 ≈ 2.63, or about a 62% reduction. This is a representative comparison, not a controlled benchmark proving a general speed improvement. The V4 near-target crouch run is not comparable to a full-range crouch. No physical smoothness, power or vibration metric was measured.

![Measured joint traces](../evidence/plots/stand_motion.png)

![Final encoder errors](../evidence/plots/stand_error.png)

The native standing trial has a maximum error of 6 counts (~0.527° encoder-equivalent), zero recorded communication errors and zero accepted isolated temperature anomalies. The corresponding selected V3 standing trial has a maximum of 9 counts (~0.791°). No encoder accuracy, joint backlash or foot placement uncertainty is implied by these numbers.

## Final archive additions

Four additional raw logs from the final submitted directory were archived losslessly. The near-target paired stand completed (max error 15 counts); the paired crouch, single-leg lift and diagonal lift aborted on temperature guards. The diagonal run issued four native goals (IDs 2, 3, 11, 12) before ID 3 reported temperature 50 and the controller aborted; a subsequent torque-off verification event exists. No second-pair completion or full successful diagonal cycle is established by that log. The videos show supported articulation but are not matched to the logs.

## Reproduce

See [derived trial table](../evidence/derived/representative_trials.csv), [all runs](../evidence/derived/run_summary.csv) and [analysis report](../evidence/derived/analysis_report.txt). The run name maps directly to its compressed log via [manifest](../evidence/telemetry_manifest.csv).

The four V4 coordinated demos aborted; the selected 33.282 s run reached the end of FL and RR patterns before stopping during FR flexion. Three V4 single-leg lift logs completed. Earlier all-leg sequential sagittal and lateral patterns did complete. Do not combine these successes into a claim that the latest all-leg demo or ground walking passed.
