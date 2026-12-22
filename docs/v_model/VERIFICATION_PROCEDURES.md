# Verification procedures — draft
All limits are provisional unless reviewed at SRR/TRR. Hardware tests require appropriate support, verified power path and disconnect. Never deliberately stall a motor or drive into hard stops. Use TEST_REPORT_TEMPLATE.md for each test. Keep failures and rerun history.

| ID | Procedure | Evidence |
|---|---|---|
| VT-01 | Install documented Python environment; run prior and new unit tests; record commit and dependencies | pytest/unittest log |
| VT-02 | Verify each ID and physical location, both adapters, known port mapping; after supported power cycle verify persistence; record all bus feedback | Scan output, mapping table, hardware labels |
| VT-03 | Inspect exact servo/adapter/connector ratings, polarity, supply voltage and cell monitoring, protection and disconnect; conduct unloaded then escalating separately approved tests using suitably rated external measurements | Power diagram, component datasheets, voltage/current traces, no unexplained heat |
| VT-04 | Check fixture supports body and links independent of torque; clear swept path, accessible disconnect; stop if condition changes | Physical checklist and fixture photo |
| VT-05 | ID1 fixed-pose stationary read (30 samples) then 3 return-to-mark captures x10; extend to all joints reference and endpoint captures | Raw counts, spreads, drift trend, mechanical inspection |
| VT-06 | Capture reference and two safely interior endpoints each; compute direction from URDF sign; verify angle source, candidate range/margin and repeatability; review all 12 | calibration_evidence.json, reference_angles.json, candidate calibration |
| VT-07 | Review wizard source; confirm only explicit torque-disable writes, no movement/broadcast/EEPROM; run tests; supported release readback | Code review, test log, release evidence |
| VT-08 | Test wrong sign/limits/NaN/uncalibrated requests with fake bus; check zero command on invalid input | Unit tests |
| VT-09 | TRR approval; isolate selected actuator or approved supported configuration; validated feedback and power thresholds; 1° initial motion; direction and actual motion measured independently; stop for unexpected motion/error | Position/telemetry logs, video and tracking result |
| VT-10 | Verify FK/IK/Jacobian numerically with original model; check physical leg against CAD and reference fixture; preapprove tolerance | Simulation evidence and measured foot comparisons |
| VT-11 | Simulated posture → supported physical posture → loaded only after passed power review; initial durations short and increment only if conditions permit; log all trials including faults | Trial reports and video |
| VT-12 | Verify crawl support polygon and collision-free trajectories in simulation; physically run only after posture and power passes; progress from small weight transfer to steps | Trajectory, stability metrics, video and actual distance |
| VT-13 | Review traceability, evidence, upstream attribution/license, pinout/diagram and honest limitations; tag release with exact Git SHA | Release checklist, README |
| VAL-01 | Validate demonstration suitability against N-01 through N-04; publish only verified capabilities; document incomplete crawl or unsupported hardware constraints | Demo video, release report |

Abort conditions for all powered motion: unexpected motion, fault/status errors, voltage/current/temperature excursions beyond approved limits, mechanically unstable support, cable strain, unusual odor/heat/noise, loss of communication or operator unable to reach disconnect. Software torque disable is best effort, not a safety-rated stop.
