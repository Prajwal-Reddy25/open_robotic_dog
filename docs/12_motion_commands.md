# 12 — Motion command reference

> [!IMPORTANT]
> These commands refer to the current archived V4 source, not a loaded locomotion controller. All previews below are offline. The project is closed as a supported joint-space prototype; no additional hardware trial is required for publication.

## Setup

From the repository root, activate the Python environment:

```bash
python3 -m venv .venv    # only if it does not exist
source .venv/bin/activate
python -m pip install -r commissioning/requirements.txt
python commissioning/pose_controller.py list
```

Measured stand and crouch are available. The archived sitting record returns REVIEW because of out-of-interval samples. The original source reports are intentionally retained unmodified.

## Supported stand and crouch — offline previews

```bash
python commissioning/synchronized_robot.py stand  --mode paired --speed 3
python commissioning/synchronized_robot.py crouch --mode paired --speed 3

python commissioning/synchronized_robot.py stand  --mode sequential --speed 3
python commissioning/synchronized_robot.py crouch --mode sequential --speed 3

python commissioning/synchronized_robot.py stand  --mode whole --speed 5
python commissioning/synchronized_robot.py crouch --mode whole --speed 5
```

| Mode | Group behavior |
|---|---|
| sequential | One active servo per group |
| paired | At most one active servo per bus per group |
| whole | Eight HFE/KFE goals may be issued in one group; HAA corrections are separate |

The archived sequential baseline can also be previewed with `python commissioning/crouch_robot.py stand` or `crouch`. Use V4 for the final profile-control implementation.

## Leg movements — offline previews

```bash
python commissioning/supported_gait.py lift --leg fl --mode sequential --amplitude 1 --speed 3
python commissioning/supported_gait.py lift --leg all --mode sequential --amplitude 1 --speed 3
python commissioning/supported_gait.py sagittal --leg all --mode sequential --amplitude 1 --speed 3
python commissioning/supported_gait.py lateral --leg all --mode sequential --amplitude 1 --speed 3
python commissioning/supported_gait.py demo --leg all --mode sequential --amplitude 1 --speed 3

# Larger coordinated candidate used in recorded V4 experiments (offline preview):
python commissioning/supported_gait.py demo --leg all --mode coordinated --amplitude 3 --speed 5
```

Legs: fl, fr, rl, rr, all. All-leg patterns visit FL, RR, FR, RL. Amplitudes 1–3 produce progressively larger encoder-space offsets, not measured foot heights. Modes: sequential or coordinated (up to two joints of a leg per active group, with paired posture recovery). Speed profiles: 1–6, default 3; these are profile selectors, not physical velocity units. No ground contact, balance or foot-trajectory control is implemented. Use explicit amplitude 1 for the smaller offline preview, since the V4 CLI defaults to 3.

## Diagonal-pair motion — offline preview

```bash
python commissioning/diagonal_gait.py lift --pair all --amplitude 1 --speed 3
python commissioning/diagonal_gait.py sagittal --pair all --amplitude 1 --speed 3
```

See [diagonal-pair motion](13_diagonal_gait.md). No full hardware cycle was validated in the recorded diagonal trial.

## Sitting

```bash
python commissioning/pose_controller.py list
# Expect rejection of the archived unsupported sitting candidate:
python commissioning/pose_controller.py plan --from crouch --to sit --output /tmp/dog_sit_preview.csv
```

No accepted sit pose exists. Do not edit the bounds or recorded counts to manufacture a passing result. To develop a supported sit candidate in a future separately qualified hardware session, the CLI provides `teach-sit` with a **new** `--sit` path and subsequent offline plan/review commands. This is not necessary for the current release. The native V4 posture CLI only accepts stand and crouch.

## Hardware execution syntax — archival reference only

> [!WARNING]
> Do not execute on the current unqualified setup. The recorded hardware runs used operator-confirmed external support, but independent branch current limiting and peak-current headroom were not demonstrated. Resolve electrical/thermal faults and verify protected branches, physical cutoff, independent support of body and links, port mapping, mechanical clearance and current headroom before any future powered experiment. Native commands may continue after host or USB failure; successful exit intentionally disables torque. Never remove the fixture or bypass angle, temperature, status or tracking guards.

Actual USB mapping during the experiments: A=/dev/ttyACM0 (IDs 1–6), B=/dev/ttyACM1 (IDs 7–12). Those names can change; identify before attempting any future powered trial. Once independently qualified, the matching V4 syntax is:

```bash
# Conditional examples ONLY, not a current release test requirement:
python commissioning/synchronized_robot.py stand --mode paired --speed 3 --a /dev/ttyACM0 --b /dev/ttyACM1 --execute
python commissioning/synchronized_robot.py crouch --mode paired --speed 3 --a /dev/ttyACM0 --b /dev/ttyACM1 --execute
python commissioning/supported_gait.py lift --leg fl --mode sequential --amplitude 1 --speed 3 --a /dev/ttyACM0 --b /dev/ttyACM1 --execute
```

The same `--execute` flag switches the other V4 previews to hardware operation; whole/ coordinated modes additionally require independently verified branch load capacity. Do not infer this from earlier successful endpoint trials. On a stop keep support, use the disconnect if torque is uncertain, and investigate the cause before any restart. No automatic retry of a real overtemperature or out-of-range condition is appropriate.

## Evidence and offline verification

```bash
python tests/test_native_motion.py
python tests/test_diagonal_gait.py
PYTHONPATH=commissioning python -m unittest discover -s commissioning/tests -v
python tools/analyze_evidence.py --no-plots
```

For plots, install Matplotlib and run the analyzer without `--no-plots`. Raw archived telemetry is gzip-compressed; the legacy per-log inspector expects uncompressed JSONL. For example:

```bash
gzip -dc evidence/telemetry/sync_v4_whole_stand_20261222T004834_357727Z.jsonl.gz > /tmp/dog_stand_log.jsonl
python commissioning/synchronized_robot.py --inspect-log /tmp/dog_stand_log.jsonl
```

Do not use the example as a new movement command. See [results](07_experiments.md) and [limitations](10_limitations.md).
