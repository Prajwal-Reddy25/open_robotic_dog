# M4.3/M4.4 — pose-controller verification proposal

| Requirement | Verification | Status upon delivery |
|---|---|---|
| PC-01: load all 12 measured stand/crouch joints and original wrap evidence | SHA-256, frame-summary recomputation, unit tests | Offline verified with synthetic fixture from latest pasted medians |
| PC-02: record true supported sit without writes | Hardware torque-off acquisition, candidate bounds | Not run |
| PC-03: interpolate each named pose transition inside candidate count bounds | Unit tests and CSV preview | Offline verified |
| PC-04: no coordinated goals without exact transition release | Unit tests with missing/mismatched/pending evidence | Offline verified |
| PC-05: diagnose faults and attempt torque-disable for each attempted ID | Mocked stop-all and feedback tests; physical verification pending | Partial offline |
| PC-06: actual 12-axis supported motion | Individually verified axes, verified power path and supported mechanical path, hardware log | BLOCKED |
| PC-07: stable self-supported stance, sit or walk | Independent loaded stability/electrical verification and controller appropriate to load | OUT OF SCOPE |

The previous reverse-motion test failed position tracking, 8 counts residual.
Configured deadbands read 1 count each. Retain the failed evidence. Do not
change EEPROM gains/deadbands or mark individual 12-axis acceptance complete.
