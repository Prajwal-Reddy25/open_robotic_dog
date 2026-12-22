---
title: OpenRoboticDog — V-model engineering plan
cssclasses: [engineering-notes]
---
# V-model plan — baseline draft B0.1

**Scope:** educational low-speed 12-DOF quadruped prototype using ST3215, two serial adapters and host laptop/Pi 4B. Minimum viable physical demonstration: stand, sit, controlled lowering and conservative crawl if power and mechanical tests pass. No dynamic trotting, autonomous navigation, industrial certification, or safety-rated use. Preserve existing models and simulation and retain mechanical parts for future actuator conversion.

> [!important] Retrospective baseline
> The project started before this V-model baseline. M0–M3 simulation milestones and M4.0–M4.1 hardware progress are user-reported; preserve original dates and evidence. Do not retroactively label reviews as passed or fabricate design/verification records. This is a draft planning baseline, not a claim of a compliant certified lifecycle.

```mermaid
flowchart TD
    A["Stakeholder needs / ConOps"] --> B["System requirements"]
    B --> C["Subsystem architecture"]
    C --> D["Detailed design"]
    D --> E["Implementation"]
    E --> F["Component verification"]
    F --> G["Subsystem integration / verification"]
    G --> H["System verification"]
    H --> I["Mission validation"]
    A -. "Acceptance scenarios" .-> I
    B -. "System verification plan" .-> H
    C -. "Integration test plan" .-> G
    D -. "Unit / component test plan" .-> F
    classDef definition fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef impl fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef ver fill:#dcfce7,stroke:#16a34a,color:#14532d
    class A,B,C,D definition
    class E impl
    class F,G,H,I ver
```

## Needs and ConOps
- N-01: Demonstrate physical ST3215 quadruped posture and locomotion within conservative load/environment constraints.
- N-02: Quantify kinematic correctness and physical repeatability.
- N-03: Document electrical limitations and avoid damaging reusable actuators.
- N-04: Deliver reproducible, traceable GitHub portfolio with source, test reports, demonstrative video and limitations.

Operating sequence: power-off inspection → supported commissioning → individual joint verification → single-leg testing → unloaded posture → loaded posture under approved power/test setup → optional crawl → controlled stop → power disconnect. Offline simulation remains a separate verification activity; no inference that simulated pass equals physical pass.

## Design decomposition
| Subsystem | Baseline design |
|---|---|
| Mechanical | OpenRoboticDog printed body, 4 legs x 3 axes; actual parts/horn indexing to be recorded |
| Actuators | Twelve unique IDs, two buses; front 1–6, rear 7–12 |
| Electrical | 3S LiPo variant reported; protected and rated distribution to be verified; Pi separate supply initially |
| Host | Ubuntu laptop for commissioning; Pi 4B for later deployment |
| HAL | Feetech SDK raw feedback, explicit torque state, separate buses, logging |
| Calibration | Measured encoder reference/sign/range, repeatability screen, review before install |
| Kinematics | Existing validated FK/IK/Jacobian; model frame consistent with physical mapping |
| Control | Joint/trajectory guards, state machine, slow supported transitions, crawl if safe |
| Testing | Unit tests, supported bench checks, subsystem verification, physical demonstrations |

## Reviews / gates
| Gate | Exit evidence | Current |
|---|---|---|
| SRR | Needs, draft requirements, measurable acceptance, scope and risks reviewed | DRAFT |
| PDR | Interface/architecture, power strategy, CAD/URDF, verification strategy reviewed | DRAFT |
| CDR | Calibration and detailed test procedures, limits, safety mechanism, configuration baseline reviewed | OPEN |
| TRR | Verified power paths, mechanical fixture, abort criteria, operator plan and test equipment | OPEN |
| SVR | Physical system tests and trace matrix disposition | NOT STARTED |
| Release | Validated use cases, reproducible instructions, licenses, results/limitations, tagged code | NOT STARTED |

M0–M3: user previously reported simulation PASS (M3 standing 10/10 trials, 60s); retrieve evidence, confirm version and conditions. M4.0: IDs assigned, reported. M4.1: both buses working with 12 connected, reported; retain actual scan/feedback logs and verify power separately. M4.2: in progress; repeatability anomaly open. M4.3–M4.7: pending. No new physical result is asserted.

## Configuration management
Store source and tests in Git. Save logs with date/run ID, commit SHA, configuration hash, hardware variant, operator and environment. Preserve raw readings and report calculations; separate simulated from physical results. Record changes to requirements, calibration, hardware or test acceptance in a change log; assess affected tests and rerun. Do not commit credentials, private paths or bulky raw videos unnecessarily. Attribute upstream mechanical design/license.

### Evidence structure
```text
docs/v_model/
  V_MODEL_PLAN.md
  requirements.csv
  VERIFICATION_PROCEDURES.md
  RISK_REGISTER.md
  TEST_REPORT_TEMPLATE.md
evidence/
  simulation/
  hardware/
    M4.1_bus/
    M4.2_calibration/
    M4.3_joint/
    M4.4_posture/
    M4.5_crawl/
docs/
  architecture/
  limitations/
```

## References
- SEBoK, [Sequential Development Approach](https://sebokwiki.org/wiki/Sequential_Development_Approach).
- SEBoK, [System Realization](https://sebokwiki.org/wiki/System_Realization).
- NASA, [Model-Based Systems Engineering (V-model)](https://www.nasa.gov/wp-content/uploads/2025/01/model-based-systems-engineering-2025-final-508.pdf).
- Waveshare, [ST3215 specifications](https://docs.waveshare.com/ST3215_Servo).
- Waveshare, [Adapter A FAQ](https://docs.waveshare.com/Bus_Servo_Adapter_A/FAQ).
