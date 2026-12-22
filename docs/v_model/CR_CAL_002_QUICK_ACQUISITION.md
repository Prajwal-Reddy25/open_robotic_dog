# CR-CAL-002 — Simplify exploratory acquisition, retain verification

**Status:** Proposed requirement/method change, pending operator review. Original V-model baseline and evidence remain intact.

## Trigger / observed evidence
Operator manually recreated a nominal standing pose three times. All 12 joints returned stationary spread 0 counts within each of 3 captures. Between-pose spreads: IDs 1–12 = 47, 25, 136, 7, 56, 141, 60, 81, 239, 77, 130, 243 counts. One joint passed the original provisional 8-count between-capture screening criterion; 11 required review. This does not isolate a sensor fault from physical repositioning, mechanical slip or compliance. Preserve original raw data and label the test condition accurately.

## Controlled change
- Split exploratory acquisition (one taught pose and continuous safe manual sweep) from independent repeatability verification.
- CAL-01 / VT-05: remain OPEN for independently reproducible jig/marker test; user-reported stationarity is separate from between-pose repeatability. Do not waive unexplained mechanical drift.
- CAL-02 / VT-06: one-session candidate raw bounds are acceptable input to detailed review; actual model angles, direction, wrap, conservative limits and low-amplitude physical motion still require independent verification.
- CAL-03 / VT-07: quick acquisition is read-only, no torque or EEPROM writes, no movement. Prior release tool remains separate and explicitly confirmed.
- CTL-01 / CTL-02: no change; candidate is not active controller configuration.
- HW-02 / HW-03: no change; verified electrical ratings and independent support required before testing.
- Proposed new test VT-06A: execute quick calibration, capture all 12 stationary references and continuous sweep logs; review candidate coverage, raw extrema, margin and suspicious wrap, confirm active config unchanged. Acceptance is acquisition only, not hardware motion or system safety.

## Verification / trace
- Component: execute prior 23 + new 12 offline unit tests; preserve log.
- Integration: perform VT-06A on actual hardware with correct ports, supported links and approved power path. Save timestamped reference.csv, sweep.csv, range_report.json and session.json.
- System: no loaded movement or crawl result inferred from acquisition.
- On change approval, update requirements.csv and procedure baseline with revision, date and reviewer. Keep original results and document rationale.
