# 02 — System architecture

## Physical joint addressing

| Leg | HAA | HFE | KFE | Bus |
|---|---:|---:|---:|---|
| Front-left (FL) | 1 | 2 | 3 | A |
| Front-right (FR) | 4 | 5 | 6 | A |
| Rear-left (RL) | 7 | 8 | 9 | B |
| Rear-right (RR) | 10 | 11 | 12 | B |

A = /dev/ttyACM0, B = /dev/ttyACM1 during the recorded trials, baud 1,000,000. USB enumeration can change. Twelve model-number responses were recorded as 777; no claim about firmware compatibility across all ST3215 variants.

## Software responsibilities

```mermaid
flowchart TD
    C[CLI: synchronized_robot / supported_gait] --> M[robust_motion: V4]
    M --> P[pose_controller: validation]
    M --> D[commission: bus + feedback]
    P --> E[wrap_analysis and pose_report]
    D --> S[Two adapter buses]
    M --> L[JSONL evidence]
    L --> O[Offline analysis and plots]
    Q[quick_calibration / guided_calibration] --> E
    T[teach_poses] --> E
```

- `commission.py`: serial transport, feedback, commissioning commands.
- `quick_calibration.py`, `guided_calibration.py`: measurement acquisition and reference review.
- `analyze_wrap.py`: offline modulo reconstruction and review-only envelopes.
- `teach_poses.py`, `pose_controller.py`: pose evidence and offline interpolation/validation.
- `crouch_robot.py`: earlier sequential controller.
- `synchronized_robot.py`, `supported_gait.py`: posture/group and per-leg orchestration.
- `robust_motion.py`: V4 native goals, telemetry, bounded transport recovery, guard policies.
- `tools/analyze_evidence.py`: independent offline data integrity verification and plotting.

## Controller lifecycle

```mermaid
flowchart TD
 A[Offline plan or live read] --> B{Inside review corridor?}
 B -->|No| X[Reject]
 B -->|Yes| C[Operator setup confirmation]
 C --> D[Seed current position; verify state]
 D --> E[Native endpoint and profile]
 E --> F[Poll all joint feedback]
 F -->|Healthy; settled| G[Release torque and verify]
 F -->|Eligible transport error| H[Bounded recovery with re-read]
 H --> D
 F -->|Guard / uncertain state| I[Abort; attempt torque-off]
 G --> J{More groups?}
 J -->|Yes| D
 J -->|No| K[Final endpoint result]
 I --> L[Retain independent fixture / use physical disconnect if needed]
```

The software is not an independent hardware interlock. Simultaneous goals are issued in software sequence, not hardware-atomic synchronization. The controller does not establish a stable support polygon, contact forces or collision-free whole-body trajectory.
