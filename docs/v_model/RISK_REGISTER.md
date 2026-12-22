# Risk register — draft

| ID | Hazard or project risk | Mitigation | Owner/status |
|---|---|---|---|
| R-01 | Adapter/cable overheats under multi-servo load | Verified ratings; appropriate external rated power distribution if required; protected supply, measured current; no loaded test before VT-03 | Operator / OPEN |
| R-02 | Robot drops during torque release | Support body and all affected links independently; no hands in sweep; disconnect available | Operator / OPEN |
| R-03 | Collision at hard stop or simultaneous joint configuration | Conservative inner endpoints; avoid powered stop search; model and physical validation of multi-axis trajectory | Control/mechanical / OPEN |
| R-04 | Progressive encoder shift from slip, compliance, gear/sensor defect | Mark horn/housing, inspect fasteners, stationary and repeated approached-pose test; quarantine anomalous ID | Calibration / OPEN |
| R-05 | Encoder wrap causes wrong target | Reject suspicious wrap/non-wrapping interval >=180°; resolve indexing separately | Software / OPEN |
| R-06 | Torque re-enabled after brownout or reboot | Power state management and direct readback, support before any enabling; no automatic recovery | Electrical/HAL / OPEN |
| R-07 | Incorrect joint sign or wrong device mapping | Physical ID verification, URDF sign checks, small single-axis motion only after TRR | Calibration / OPEN |
| R-08 | LiPo damage, voltage sag or over-discharge | Manufacturer-compatible charger, cell monitoring, suitable protection/disconnect and inspected battery | Electrical / OPEN |
| R-09 | GitHub overclaims capability with simulation-only evidence | Separate simulation and physical results, retain failures, version/evidence traceability | Release / OPEN |
| R-10 | Software/fault detection not safety-rated | Hardware disconnect and supervised supported tests; no guarantee of stop after serial loss | Operator / OPEN |
