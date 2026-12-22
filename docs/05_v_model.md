# 05 — V-model lifecycle and change history

This is a retrospective, evidence-based V-model closure, not regulatory certification or a claim that formal design reviews occurred before implementation. Original engineering drafts and change notes are preserved in [v_model/](v_model/).

```mermaid
flowchart LR
 A[Project scope / requirements] --> B[System architecture]
 B --> C[Bus integration / calibration design]
 C --> D[Controller implementation]
 D --> E[Unit tests and offline planning]
 E --> F[Servo / group integration tests]
 F --> G[Supported system demonstration]
 G --> H[Scope acceptance and limitations]
 A -. traceability .-> H
 B -. traceability .-> G
 C -. traceability .-> F
 D -. traceability .-> E
```

| Development stage | Verification evidence |
|---|---|
| Scope | Requirements and excluded loaded locomotion |
| Bus and calibration design | ID responses, manual sweep, wrap analysis, pose reports |
| Sequential controller | Individual-joint endpoints, torque release, seed-write handling |
| Paired/group motion | Coordinated group logs; temperature and communication interruptions |
| V3 recovery | Live start in reviewed corridor, bounded read retries, improved recovery |
| V4 native motion | Native goals with speed/acceleration, offline unit tests and observed hardware trials |
| Diagonal-pair extension | Grouping tests and supported video; one recorded hardware abort |
| Closure | Publish both completed and aborted runs, no ground-walking claim |

Changes were driven by observations: manual repeatability difficulties → continuous sweep; wrap → reduced intervals; sit rejection → crouch scope; goal write affecting torque → seed verification; excessive interruption from transport errors → bounded recovery; stepwise motion → native servo profiles; abrupt temperature samples → limited independent rechecks for eligible readings only. Genuine/uncertain fault states remain abort conditions. Later V4 full gait tests remained incomplete.

Configuration baseline: the source and collected data archived in [release v1.0.0](https://github.com/Prajwal-Reddy25/open_robotic_dog/releases/tag/v1.0.0). The Git history preserves the published release and diagonal-motion development, but exact source revisions for earlier hardware trials are not established. The evidence manifest identifies the raw log bytes, not the controller commit used for each trial. Earlier script names and outcomes are historical; they are not all exactly reproducible with V4.
