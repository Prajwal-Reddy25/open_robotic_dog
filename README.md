# OpenRoboticDog — 12-DOF Quadruped Hardware Integration

**Hardware commissioning and supported joint-space motion-control prototype** · December 2026

A physical four-legged robot with twelve ST3215 serial-bus servos. This project investigates the integration, calibration, feedback, motion control and verification of a low-cost quadruped actuator system. It deliberately stops short of load-bearing locomotion.

**Mechanical design credit:** [garciamathias/OpenRoboticDog](https://github.com/garciamathias/OpenRoboticDog) (confirm this is the exact source of the printed parts before publishing). The builder 3D-printed and assembled the unmodified upstream mechanical design. This repository contributes hardware integration, commissioning, Python control, telemetry analysis and engineering verification, not new CAD. See [ATTRIBUTION.md](ATTRIBUTION.md).

> **Release scope:** Supported standing/crouching geometries, sequential and coordinated actuator motion, and unloaded leg-motion patterns. The robot is externally powered and tethered to a laptop. Self-supported stance, sitting, forward/sideways ground walking, autonomous operation and integrated battery/embedded deployment are not validated. No demonstration video is included.

## Results and engineering evidence

| Capability | Result |
|---|---|
| Two serial buses; 12 responding actuators | Demonstrated |
| Torque-disabled reference/sweep acquisition and encoder-wrap analysis | Completed for review; joint-angle reference repeatability unresolved |
| Taught stand and crouch geometry | Supported endpoint tests completed |
| Whole-body HFE/KFE motion (8 concurrently active joints, 4 per bus) | Successful supported trials; power headroom not externally measured |
| Native profiled motion | Representative full-range standing trial: 4.534 s, maximum endpoint error 6 counts (0.527° encoder-equivalent) |
| Streamed V3 comparison | Representative full-range standing trial: 11.941 s, maximum error 9 counts |
| All-leg sagittal/lateral joint-space patterns (earlier controller) | Completed in supported sequential trials |
| V4 coordinated all-leg demo | Interrupted by temperature guards; incomplete |
| Software unit tests, V4 | 13/13 passed in original run and offline reproduction; 78/78 commissioning tests passed in reproduction |
| Unsupported standing / ground locomotion | Not achieved; legs folded after torque release in user-reported trial |

![Recorded V3 and V4 standing trajectories](evidence/plots/stand_motion.png)

The plotted traces are actual encoder readings from two selected runs, not simulated motion. The V4 crosses are issued endpoint commands, not measured internal ramp trajectories. Compare complete standing transitions only; crouch trials may start from different intermediate poses.

## Architecture

```mermaid
flowchart LR
  H[Laptop: Python controller] <-->|USB serial| A[Bus adapter A]
  H <-->|USB serial| B[Bus adapter B]
  P1[Separate 12 V 5 A adapter] --> A
  P2[Separate 12 V 5 A adapter] --> B
  A <-->|IDs 1–3| FL[Front left]
  A <-->|IDs 4–6| FR[Front right]
  B <-->|IDs 7–9| RL[Rear left]
  B <-->|IDs 10–12| RR[Rear right]
```

All legs: hip abduction/adduction (HAA), hip flexion/extension (HFE), knee flexion/extension (KFE). Motion is taught in encoder-count space. This is not a calibrated Cartesian-foot controller.

## Repository navigation

- [Requirements and acceptance criteria](docs/01_requirements.md)
- [System architecture](docs/02_architecture.md)
- [Electrical integration](docs/03_electrical.md)
- [Calibration and motion mathematics](docs/04_calibration_motion.md)
- [V-model lifecycle and changes](docs/05_v_model.md)
- [Verification procedures and results](docs/06_verification.md)
- [Experimental evidence and results](docs/07_experiments.md)
- [Requirements traceability](docs/08_traceability.md) · [machine-readable CSV](docs/traceability.csv)
- [Fault and failure analysis](docs/09_faults.md)
- [Limitations and future work](docs/10_limitations.md)
- [Project closure and portfolio](docs/11_closure.md)
- [Motion command reference and operating boundaries](docs/12_motion_commands.md)
- [Evidence guide and manifest](evidence/README.md)
- [Original commissioning code](commissioning/)
- [Attribution and release checklist](ATTRIBUTION.md)
- [Publication review](docs/PUBLICATION_REVIEW.md)

## Reproduce the offline evidence

From the repository root, with Python 3.12 recommended:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r commissioning/requirements.txt
pip install matplotlib
python tests/test_native_motion.py
PYTHONPATH=commissioning python -m unittest discover -s commissioning/tests -v
python tools/analyze_evidence.py
python commissioning/synchronized_robot.py stand --mode whole --speed 5
python commissioning/supported_gait.py demo --leg all --amplitude 3 --speed 5
```

The last two commands are offline previews without `--execute`. They do not connect to hardware. The included calibration artifacts are for this particular assembly, not reusable safety limits for another build.

> [!WARNING]
> The commissioning code is experimental, not safety-rated. Native position goals can persist after a host/USB failure. Torque release can cause collapse. The hardware scripts are retained for reproducibility of the supported experiments only; do not use them to run an unsupported robot or presume that a 5 A power label proves multi-servo capacity. See the [limitations](docs/10_limitations.md).

## Evidence policy

The archive retains successful and aborted logs, test output and calibration measurements. No simulated trajectory is passed off as a measured result. Later test support conditions are not independently established by program flags. The recorded unsupported failure is disclosed. A separate simulation project may investigate locomotion; it is not evidence of this hardware's capabilities.

See [ATTRIBUTION.md](ATTRIBUTION.md) before publishing.
