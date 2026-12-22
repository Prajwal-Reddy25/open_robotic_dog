---
title: OpenRoboticDog — Hardware commissioning M4.1–M4.3
cssclasses: [engineering-notes]
---

# Hardware commissioning guide

> [!NOTE]
> Historical commissioning-stage guide retained for development traceability. The current release uses the already captured evidence; for current commands, use [the motion command reference](../docs/12_motion_commands.md). Do not install older add-on archives over the released controller. Any future hardware trial requires separate verification of power, support and clearance.

**Starting point:** 12 ST3215 servos assigned IDs 1–12. Body mechanically assembled. This package does not assign IDs again, alter EEPROM, or implement loaded standing/walking.

> [!danger] Safety gate
> Use supported, unloaded tests with a stable support under the body and support for any link that may fall. Power off before changing servo connectors. Provide a rated physical power disconnect, protection and appropriately rated wiring; keep hands clear of moving joints. Never connect a 3S LiPo directly to the Raspberry Pi. The software is not an emergency stop, power limiter, or safety-rated controller. A communication loss can leave a servo holding its last command. A powered servo can move even if this program has not requested motion. Never assume a torque-off command has succeeded without checking feedback and physically securing the mechanism.

## 1. Files

- `commission.py`: read-only ping/status, offline measured calibration, explicit supported one-joint torque-off/jog.
- `joint_calibration.json`: all 12 entries initially empty, unique ID mapping.
- `requirements.txt`: SDK dependency list.
- `tests/test_commission.py`: offline conversion, limit, sequencing and fault-cleanup tests.
- `README.md`: workflow.

## 2. Install on the Ubuntu laptop

Download and extract the ZIP inside your existing project:

```bash
cd ~/robotics-projects/open_robotic_dog
unzip -n ~/Downloads/OpenRoboticDog_Commissioning_M4.zip
sudo apt install python3-venv python3-pip unzip
python3 -m venv .venv   # skip if you already have this environment
source .venv/bin/activate
python -m pip install -r commissioning/requirements.txt
python -m unittest discover -s commissioning/tests -v
python commissioning/commission.py calibration-report
```

If your virtual environment already exists, activate it rather than recreating it. Test and record package versions:
```bash
python -m pip show ftservo-python-sdk pyserial
python -m pip freeze > commissioning/installed_versions.txt
```

## 3. M4.1 — Read-only connection and feedback

### Layout

| Bus | Leg | ID |
|---|---|---|
| A | Front left | 1, 2, 3 |
| A | Front right | 4, 5, 6 |
| B | Rear left | 7, 8, 9 |
| B | Rear right | 10, 11, 12 |

Each triplet = HAA, HFE, KFE.

```mermaid
flowchart TD
    L["Laptop / Pi 4B"] -->|"USB serial"| A["Bus A"]
    L -->|"USB serial"| B["Bus B"]
    A --> FL["FL: 1–3"]
    A --> FR["FR: 4–6"]
    B --> RL["RL: 7–9"]
    B --> RR["RR: 10–12"]
    classDef host fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef front fill:#cffafe,stroke:#0891b2,color:#164e63
    classDef rear fill:#dcfce7,stroke:#16a34a,color:#14532d
    class L host
    class A,FL,FR front
    class B,RL,RR rear
```

This diagram describes logical communications only, not a power wiring harness.

A Waveshare ST3215 12 V variant is rated 0.9 A at rated load, 2.7 A stalled and 0.2 A at no load. Six servos at rated load sum to 5.4 A, exceeding the Adapter A's stated 5 A maximum. Three servos stalled sum to 8.1 A. Actual current must be measured and controlled; connector and cable ratings must also be validated. Start with one connected leg, supported and unloaded, using an appropriately current-limited source. If 3S LiPo is used, verify exact servo, adapter, battery and protection compatibility. Do not do loaded tests until the power topology is assessed. Pi 4B should initially use its separate rated USB-C supply.

### Identify ports

```bash
ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null
ls -l /dev/serial/by-id/ /dev/serial/by-path/
```

Connect each adapter separately to identify it. Use a unique persistent path if available; adapters can share identical serial IDs. If a port is not accessible, check group membership with `groups` and use `sudo usermod -aG dialout "$USER"` on Ubuntu if necessary, followed by logout/login.

Set the variables after verifying the actual paths, not blindly:
```bash
A=/dev/ttyUSB0
B=/dev/ttyUSB1
```

### One leg at a time

Power off between cable changes. Verify supported, unloaded joints and appropriate power before energizing. Start with FL only on A, not both legs. Use the actual path. Repeat each leg on its corresponding bus.

```bash
python commissioning/commission.py --port "$A" scan --ids 1 2 3
python commissioning/commission.py --port "$A" status --ids 1 2 3 --samples 10 --csv commissioning/logs/fl.csv
# power off; connect only FR on A
python commissioning/commission.py --port "$A" scan --ids 4 5 6
python commissioning/commission.py --port "$A" status --ids 4 5 6 --samples 10 --csv commissioning/logs/fr.csv
# power off; connect only RL on B
python commissioning/commission.py --port "$B" scan --ids 7 8 9
python commissioning/commission.py --port "$B" status --ids 7 8 9 --samples 10 --csv commissioning/logs/rl.csv
# power off; connect only RR on B
python commissioning/commission.py --port "$B" scan --ids 10 11 12
python commissioning/commission.py --port "$B" status --ids 10 11 12 --samples 10 --csv commissioning/logs/rr.csv
```

Use new CSV filenames on repeated runs. CSV files are never silently overwritten. A scan only establishes which addresses responded, not the absence of duplicate physical IDs. For a full address sweep, include `--all`; this is slower.

After both adapters and wiring are proven suitable for **read-only, unloaded** testing, scan each full bus:

```bash
python commissioning/commission.py --port "$A" scan --ids 1 2 3 4 5 6 --all
python commissioning/commission.py --port "$B" scan --ids 7 8 9 10 11 12 --all
python commissioning/commission.py --port "$A" status --ids 1 2 3 4 5 6 --samples 10 --csv commissioning/logs/bus_A.csv
python commissioning/commission.py --port "$B" status --ids 7 8 9 10 11 12 --samples 10 --csv commissioning/logs/bus_B.csv
```

Check mode = 0 for standard limited position mode (do not change firmware parameters blindly), single-turn position in 0–4095 and no serial/servo errors. Print and preserve raw voltage, temperature, load, current, speed, status, moving and torque registers. Verify units and status semantics against the exact model and firmware before using them as limits; load is not direct torque. Servo-reported voltage is not a substitute for checking individual LiPo cell voltages or supply current.

### Gate M4.1

- [ ] All four leg scans respond with correct triplets.
- [ ] Feedback obtained without timeouts or packet errors, 10 samples per leg.
- [ ] Measured wiring/power conditions suitable even for read-only topology.
- [ ] No unusual heat, odor, movement, noise, brownouts, or wiring damage.
- [ ] Record model, adapter, battery and power architecture.

If a power path is not adequate for six servos, leave the bus tests at one leg. Do not increase fuse current to make an inadequately rated board carry more.

## 4. M4.2 — Measure encoder calibration, one servo at a time

> [!important] Geometry before commands
> Choose the robot front and axes (+x forward, +y left, +z up). Obtain the existing URDF joint axis and reference angle conventions. Software reference is not necessarily encoder 2048. The local positive angle is the right-hand rotation about the URDF joint axis. The mechanical range of the printed linkage is smaller than the servo's nominal 360 degrees.

For each joint, power off, connect only that servo, support the body and link and verify current limits. Read status first. You can explicitly disable torque on the isolated joint:

```bash
python commissioning/commission.py --port "$A" status --ids 1
python commissioning/commission.py --port "$A" torque-off --id 1
```

Do not force a geared servo by hand if it resists; if necessary, remove/decouple the link with power off, establish a safe reference on a fixture and reassemble with marked geometry. If the torque-off command fails, power off. Always keep the link supported. Bring the joint to a reproducible reference pose (for example a known URDF zero, or a measured nonzero joint angle), record the encoder count, then only if mechanically safe, observe a small known positive-angle displacement and record its count. Finally, find conservative permissible positions well **inside** mechanical travel and away from collision/cable strain; do not drive into or find a hard stop. Record raw counts (low/high) at these two positions and identify any encoder wrap.

Angle relation:
$$q_{\rm deg}=q_{\rm ref,deg}+s\frac{360}{4096}(p-p_{\rm ref}),\qquad s\in\{-1,1\}.$$

Inverse:
$$p=\operatorname{round}\left(p_{\rm ref}+s\frac{4096}{360}(q_{\rm deg}-q_{\rm ref,deg})\right).$$

Here $p$ is the encoder count. Each count is $360/4096=0.087890625^\circ$. A positive mechanical displacement causing increasing counts gives $s=+1$; otherwise $s=-1$.

The tool rejects intervals crossing 0/4095 and intervals of 180 degrees or more: if your measured travel wraps, stop and resolve the mechanical indexing or implement explicitly validated wrap-aware calibration later. Never change EEPROM offsets merely to fit this tool.

Example only (fictional data, not for your physical robot):
```bash
python commissioning/commission.py record-calibration \
  --id 1 --reference-count 2048 --reference-deg 0 \
  --positive-count 2105 --observed-min 1600 --observed-max 2500 --margin 25
python commissioning/commission.py preview --id 1 --deg 2
python commissioning/commission.py calibration-report
```

Margin is in counts, not degrees. 25 counts is approximately 2.20 degrees; this is a software default, not a verified mechanical safety margin. Increase it as needed. The recorded endpoints themselves must already be comfortably inside travel. The example uses an intentionally fictitious reference and limits. Use real measurements in production. `--replace` requires explicit choice; back up the JSON first. Record photographs and reference poses.

- [ ] 12/12 reference counts and physical angles.
- [ ] 12/12 signs confirmed relative to URDF.
- [ ] 12/12 measured conservative intervals.
- [ ] Preview commands consistent with observed travel.

## 5. M4.3 — Single-joint motion (conditional)

> [!danger] Do not run until power hardware and feedback scaling are verified.
> One servo physically connected, unloaded with the joint/link supported and the swept zone clear. Have an operator at the physical disconnect. The tool seeds goal at present position, enables torque explicitly, requests at most 5 degrees of movement, polls position and raw telemetry, and attempts to disable torque at success, error or interruption. This is not a guarantee of stopping, nor is the raw current check a hardware current limit. Speed/acceleration are small raw values (5 each); verify their meaning for your firmware and start with 1 degree. If servo motion does not settle by the hard timeout, stop and inspect rather than extending it blindly.

Example syntax using shell variables that you must set **after** confirming actual model-specific units and selecting conservative limits:

```bash
# TMAX, VMIN, IMAX must be validated raw register thresholds.
# No power-on movement command is permitted without them.
python commissioning/commission.py --port "$A" jog --id 1 --delta-deg 1 \
  --max-temp-raw "$TMAX" --min-voltage-raw "$VMIN" --max-current-raw "$IMAX"
```

Do not run the above with empty, guessed or relaxed thresholds. Confirm the dry preview independently. If movement direction is incorrect, stop, record evidence, and correct calibration. Do not install full-body posture control at this gate.

## 6. Pi transfer and next stage

Only after laptop verification, copy the folder to Pi using SSH/SCP. Use the Pi's own normal 5 V/3 A supply, create a fresh virtual environment and re-discover port names.

```bash
scp -r commissioning YOUR_PI_USER@YOUR_PI_HOST:~/open_robotic_dog/
```

Replace the user and hostname; create destination first. Then install requirements on the Pi and repeat read-only scans. Do not copy .venv or reuse ttyUSB numbers without verifying.

Next release will integrate existing FK/IK with measured geometry, calibrated joint commands and guarded synchronized per-bus trajectories, then supported single-leg movement, standing, sit/lie, and crawl gait. Angles, support polygon and power parameters must come from the physical assembly; this ZIP deliberately does not pretend they are known.

## 7. Troubleshooting and verification evidence

| Observation | Action |
|---|---|
| No port appears | Check USB data cable, adapter model and OS device listing |
| Serial permission denied | Verify dialout membership, log out/in |
| ID disappears | Power off, isolate that servo, check cable/connector, verify address and baud |
| Packet/servo error | Do not keep sending commands; check duplicate IDs, supply, data polarity and firmware |
| Raw mode not 0 | Investigate firmware configuration before enabling motion |
| Rapid voltage drop or heat | Immediately stop/disconnect if safe, assess supply/wiring/load |
| Encoder wrap | Stop; no unsupported wrap-around movements |
| Joint cannot move by hand | Do not force; mechanically decouple or use suitable controlled fixture |
| Jog timeout | Stop, check support, raw speed interpretation, signs, tracking and power |

Evidence to share: scan outputs, four CSV logs, model/voltage labels, adapter photos, battery capacity and C rating, reference pose photos, calibration JSON.

## Sources and limitations

- [Feetech Python SDK](https://github.com/ftservo/FTServo_Python) and [STS SDK control table](https://gitee.com/ftservo/FTServo_Python/blob/main/scservo_sdk/sms_sts.py).
- [Waveshare ST3215 specifications](https://docs.waveshare.com/ST3215_Servo).
- [Waveshare Bus Servo Adapter A FAQ](https://docs.waveshare.com/Bus_Servo_Adapter_A/FAQ).
- [Raspberry Pi official power requirements](https://www.raspberrypi.com/documentation/computers/getting-started.html).

Tested offline with Python 3.12 and fake bus, not physically on the user's robot, and SDK install/interface not exercised against hardware. Current/voltage/load registers remain raw pending firmware validation. The tool does not guarantee controller real-time behavior, electrical safety, collision detection, stall protection, or loaded posture stability.
