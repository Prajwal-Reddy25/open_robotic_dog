#!/usr/bin/env python3
"""OpenRoboticDog: read-only bring-up + guarded, supported one-joint tests.

No broadcast writes, EEPROM changes, standing or gait commands.
Hardware commands require Feetech ftservo-python-sdk.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "joint_calibration.json"
MAPPING = {
    1: "fl_haa", 2: "fl_hfe", 3: "fl_kfe",
    4: "fr_haa", 5: "fr_hfe", 6: "fr_kfe",
    7: "rl_haa", 8: "rl_hfe", 9: "rl_kfe",
    10: "rr_haa", 11: "rr_hfe", 12: "rr_kfe",
}
COUNTS = 4096
# STS register addresses from the Feetech SDK control table.
MODE, TORQUE, POS, LOAD, VOLT, TEMP, CURRENT, MOVING = 33, 40, 56, 60, 62, 63, 69, 66
MAX_JOG_DEG = 5.0
JOG_SPEED_RAW = 5
JOG_ACC_RAW = 5
JOG_TIMEOUT = 4.0
POSITION_TOL_COUNTS = 3

def id_type(value):
    v = int(value)
    if v not in MAPPING:
        raise argparse.ArgumentTypeError("ID must be one of 1..12")
    return v

def finite_float(value):
    v = float(value)
    if not math.isfinite(v):
        raise argparse.ArgumentTypeError("Must be finite")
    return v

def utc_now():
    return datetime.now(timezone.utc).isoformat()

def new_config():
    return {
        "schema_version": 1,
        "joints": {
            str(i): {"name": name, "bus": "A" if i <= 6 else "B",
                     "reference_count": None, "reference_deg": None,
                     "direction": None, "safe_min_count": None,
                     "safe_max_count": None, "calibrated_utc": None}
            for i, name in MAPPING.items()
        },
    }

def load_config(path=CONFIG):
    p = Path(path)
    if not p.exists():
        return new_config()
    data = json.loads(p.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or set(data.get("joints", {})) != set(map(str, MAPPING)):
        raise ValueError("Invalid calibration configuration; do not overwrite")
    for i, name in MAPPING.items():
        joint = data["joints"][str(i)]
        if joint.get("name") != name or joint.get("bus") != ("A" if i <= 6 else "B"):
            raise ValueError(f"Unexpected mapping at ID {i}")
    return data

def save_config(data, path=CONFIG):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)

def count_valid(p):
    return isinstance(p, int) and not isinstance(p, bool) and 0 <= p < COUNTS

def validate_calibration(c):
    try:
        p = c["reference_count"]
        lo, hi = c["safe_min_count"], c["safe_max_count"]
        q = c["reference_deg"]
        s = c["direction"]
        if not (all(count_valid(v) for v in (p, lo, hi)) and lo < p < hi
                and hi - lo < COUNTS // 2 and s in (-1, 1)
                and isinstance(q, (int, float)) and math.isfinite(q)):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("Missing or invalid calibration. Use a non-wrapping interval <180 deg.") from None

def calibration_from_measurements(servo_id, reference_count, reference_deg,
                                  positive_count, observed_min, observed_max, margin):
    """Measure positive_count at a known small positive displacement from reference.
    observed_min/max are two safe manually observed RAW endpoints, not hard stops.
    """
    if not all(count_valid(p) for p in (reference_count, positive_count, observed_min, observed_max)):
        raise ValueError("All encoder counts must be in [0,4095]")
    if not math.isfinite(reference_deg):
        raise ValueError("Invalid reference angle")
    if margin < 1:
        raise ValueError("Margin must be positive")
    diff = positive_count - reference_count
    # Reject tiny/no displacement and suspiciously large displacements or wrap crossing.
    if not 3 <= abs(diff) <= round(COUNTS * 20 / 360):
        raise ValueError("Positive-direction sample must be a small non-wrapping displacement (3..227 counts)")
    if not observed_min < reference_count < observed_max or not observed_min <= positive_count <= observed_max:
        raise ValueError("Reference and positive-direction sample must be inside observed interval")
    c = {
        "name": MAPPING[servo_id], "bus": "A" if servo_id <= 6 else "B",
        "reference_count": reference_count, "reference_deg": reference_deg,
        "direction": 1 if diff > 0 else -1,
        "safe_min_count": observed_min + margin, "safe_max_count": observed_max - margin,
        "calibrated_utc": utc_now(),
    }
    validate_calibration(c)
    return c

def count_to_deg(c, p):
    validate_calibration(c)
    if not count_valid(p):
        raise ValueError("Invalid encoder position")
    return c["reference_deg"] + c["direction"] * (p-c["reference_count"]) * 360 / COUNTS

def deg_to_count(c, deg):
    validate_calibration(c)
    if not math.isfinite(deg):
        raise ValueError("Angle must be finite")
    p = round(c["reference_count"] + c["direction"] * (deg-c["reference_deg"]) * COUNTS/360)
    if not c["safe_min_count"] <= p <= c["safe_max_count"]:
        raise ValueError(f"Target {p} outside calibrated safe interval")
    return p

def jog_target(c, p, delta_deg):
    validate_calibration(c)
    if not math.isfinite(delta_deg) or not 0 < abs(delta_deg) <= MAX_JOG_DEG:
        raise ValueError(f"Jog magnitude must be >0 and <= {MAX_JOG_DEG} degrees")
    if not c["safe_min_count"] <= p <= c["safe_max_count"]:
        raise ValueError("Present position outside calibrated interval")
    return deg_to_count(c, count_to_deg(c, p) + delta_deg)

class Bus:
    """Lazy-load SDK: offline commands/tests do not need serial hardware."""
    def __init__(self, path, baud):
        from scservo_sdk import PortHandler, COMM_SUCCESS
        from scservo_sdk.sms_sts import sms_sts
        self.success = COMM_SUCCESS
        self.port = PortHandler(path)
        self.packet = sms_sts(self.port)
        if not self.port.openPort():
            raise RuntimeError(f"Cannot open {path}")
        try:
            if not self.port.setBaudRate(baud):
                raise RuntimeError(f"Cannot set baud {baud}")
        except BaseException:
            self.port.closePort()
            raise

    def close(self):
        self.port.closePort()

    def check(self, comm, err, op):
        if comm != self.success or err != 0:
            raise RuntimeError(f"{op}: communication={comm}, servo_error={err}")

    def ping(self, sid):
        model, comm, err = self.packet.ping(sid)
        self.check(comm, err, f"ping ID {sid}")
        return model

    def read(self, sid, addr, width=1):
        method = self.packet.read1ByteTxRx if width == 1 else self.packet.read2ByteTxRx
        value, comm, err = method(sid, addr)
        self.check(comm, err, f"read ID {sid}, addr {addr}")
        return value

    def pos(self, sid):
        value, comm, err = self.packet.ReadPos(sid)
        self.check(comm, err, f"position ID {sid}")
        if not count_valid(value):
            raise RuntimeError(f"ID {sid}: position {value} not single-turn count")
        return value

    def feedback(self, sid):
        return {
            "utc": utc_now(), "id": sid, "joint": MAPPING[sid],
            "position_count": self.pos(sid),
            "speed_raw": self.read(sid, 58, 2),
            "mode_raw": self.read(sid, MODE),
            "torque_raw": self.read(sid, TORQUE),
            "voltage_raw": self.read(sid, VOLT),
            "temperature_raw": self.read(sid, TEMP),
            "load_raw": self.read(sid, LOAD, 2),
            "current_raw": self.read(sid, CURRENT, 2),
            "status_raw": self.read(sid, 65),
            "moving_raw": self.read(sid, MOVING),
        }

    def torque(self, sid, enabled):
        comm, err = self.packet.write1ByteTxRx(sid, TORQUE, int(enabled))
        self.check(comm, err, f"torque ID {sid}")
        if self.read(sid, TORQUE) != int(enabled):
            raise RuntimeError(f"Torque state readback mismatch ID {sid}")

    def goal(self, sid, p):
        comm, err = self.packet.WritePosEx(sid, p, JOG_SPEED_RAW, JOG_ACC_RAW)
        self.check(comm, err, f"position command ID {sid}")

def require_confirmation(message, expected="YES"):
    print(message)
    if input(f"Type {expected}: ").strip() != expected:
        raise RuntimeError("Cancelled without further commands")

def print_feedback(d):
    print(" ".join(f"{k}={v}" for k, v in d.items()))

def assert_safe_feedback(d, c, max_temp_raw, min_voltage_raw, max_current_raw):
    # Limits must be entered after checking the exact firmware/voltage/current scale.
    if d["mode_raw"] != 0:
        raise RuntimeError("Not in position mode; do not change EEPROM during commissioning")
    if not c["safe_min_count"] <= d["position_count"] <= c["safe_max_count"]:
        raise RuntimeError("Position outside measured safe range")
    if d["temperature_raw"] >= max_temp_raw:
        raise RuntimeError("Temperature limit reached")
    if d["voltage_raw"] < min_voltage_raw:
        raise RuntimeError("Voltage below configured threshold")
    if d["current_raw"] >= max_current_raw:
        raise RuntimeError("Current register threshold reached")


def arm_at_present(bus, sid, p, check):
    """Call only AFTER physical setup verification and explicit ARM."""
    def inspect():
        f = bus.feedback(sid)
        check(f)
        if f["status_raw"] != 0 or f["mode_raw"] != 0:
            raise RuntimeError(f"ID {sid}: servo fault or unexpected mode")
        if not 115 <= f["voltage_raw"] <= 126:
            raise RuntimeError(f"ID {sid}: voltage outside trial interval")
        if abs(f["position_count"] - p) > 3:
            raise RuntimeError(f"ID {sid}: moved away from seed position")
        if f["torque_raw"] not in (0, 1):
            raise RuntimeError(f"ID {sid}: unexpected torque state")
        return f

    if inspect()["torque_raw"] != 0:
        raise RuntimeError(f"ID {sid}: torque must be off at start")

    bus.goal(sid, p)
    if bus.read(sid, 42, 2) != p:
        raise RuntimeError(f"ID {sid}: seed goal readback mismatch")

    state = inspect()["torque_raw"]
    if state == 0:
        bus.torque(sid, True)
    else:
        print(f"ID {sid}: torque enabled by verified seed write")

    if inspect()["torque_raw"] != 1:
        raise RuntimeError(f"ID {sid}: torque did not stay enabled")


def run_jog(bus, sid, c, delta_deg, max_temp_raw, min_voltage_raw, max_current_raw,
            confirm=require_confirmation):
    d = bus.feedback(sid)
    assert_safe_feedback(d, c, max_temp_raw, min_voltage_raw, max_current_raw)
    if d["torque_raw"] != 0:
        raise RuntimeError("Torque must be OFF before jog. Use supported torque-off command.")
    p = d["position_count"]
    target = jog_target(c, p, delta_deg)
    print(f"ID {sid}: {p} -> {target} counts; "
          f"{count_to_deg(c,p):.3f} -> {count_to_deg(c,target):.3f} deg")
    confirm("Body AND moving link supported; ONLY selected servo physically connected; "
            "no people in swept area; hardware power disconnect reachable. "
            "Expect a small movement; torque will be disabled afterwards.", "ARM")
    # Recheck after the prompt; do not use stale pose.
    d2 = bus.feedback(sid)
    assert_safe_feedback(d2, c, max_temp_raw, min_voltage_raw, max_current_raw)
    if d2["torque_raw"] != 0 or abs(d2["position_count"] - p) > 2:
        raise RuntimeError("Pose or torque changed before arming")
    p = d2["position_count"]
    target = jog_target(c, p, delta_deg)
    try:
        # Seed present-position goal BEFORE enabling torque (avoids stale-goal jump).
        arm_at_present(bus, sid, p, lambda f: assert_safe_feedback(
            f, c, max_temp_raw, min_voltage_raw, max_current_raw))
        bus.goal(sid, target)
        deadline = time.monotonic() + JOG_TIMEOUT
        reached = False
        while time.monotonic() < deadline:
            d = bus.feedback(sid)
            print_feedback(d)
            assert_safe_feedback(d, c, max_temp_raw, min_voltage_raw, max_current_raw)
            if d["torque_raw"] != 1:
                raise RuntimeError("Torque state changed unexpectedly")
            # A large departure from planned short path is a fault, not a new command.
            if not min(p,target)-POSITION_TOL_COUNTS <= d["position_count"] <= max(p,target)+POSITION_TOL_COUNTS:
                raise RuntimeError("Unexpected motion")
            if abs(d["position_count"] - target) <= POSITION_TOL_COUNTS and d["moving_raw"] == 0:
                reached = True
                break
            time.sleep(0.05)
        if not reached:
            raise RuntimeError("Jog did not settle before timeout")
        print("Jog reached target within tolerance.")
    finally:
        try:
            bus.torque(sid, False)
            print("Selected servo torque disabled; support link until power is off.")
        except Exception as exc:
            print(f"CRITICAL: torque-off acknowledgement failed: {exc}. Use hardware disconnect.", file=sys.stderr)
            raise

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--port", help="e.g. /dev/ttyUSB0 or /dev/serial/by-path/...")
    parser.add_argument("--baud", type=int, default=1000000)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan", help="Read-only ping specified IDs")
    scan.add_argument("--ids", nargs="+", required=True, type=id_type)
    scan.add_argument("--all", action="store_true", help="Ping all legal IDs 0..253; fail on unexpected responses")
    status = sub.add_parser("status", help="Read-only telemetry; optional CSV output")
    status.add_argument("--ids", nargs="+", required=True, type=id_type)
    status.add_argument("--samples", type=int, default=1)
    status.add_argument("--interval", type=finite_float, default=0.25)
    status.add_argument("--csv", type=Path)
    off = sub.add_parser("torque-off", help="Disable one physically isolated, supported servo")
    off.add_argument("--id", type=id_type, required=True)
    rec = sub.add_parser("record-calibration", help="Offline save measured reference, direction & limits")
    rec.add_argument("--id", type=id_type, required=True)
    rec.add_argument("--reference-count", type=int, required=True)
    rec.add_argument("--reference-deg", type=finite_float, required=True)
    rec.add_argument("--positive-count", type=int, required=True)
    rec.add_argument("--observed-min", type=int, required=True)
    rec.add_argument("--observed-max", type=int, required=True)
    rec.add_argument("--margin", type=int, default=25)
    rec.add_argument("--replace", action="store_true")
    sub.add_parser("calibration-report")
    preview = sub.add_parser("preview", help="Offline: validate desired joint angle")
    preview.add_argument("--id", type=id_type, required=True)
    preview.add_argument("--deg", type=finite_float, required=True)
    jog = sub.add_parser("jog", help="One isolated, supported servo only; explicit raw safety thresholds")
    jog.add_argument("--id", type=id_type, required=True)
    jog.add_argument("--delta-deg", type=finite_float, required=True)
    jog.add_argument("--max-temp-raw", type=int, required=True)
    jog.add_argument("--min-voltage-raw", type=int, required=True)
    jog.add_argument("--max-current-raw", type=int, required=True)
    args = parser.parse_args()
    cmd = args.command
    config = load_config(args.config)
    if cmd == "record-calibration":
        if config["joints"][str(args.id)]["reference_count"] is not None and not args.replace:
            raise ValueError("Calibration exists. Back it up before using --replace.")
        c = calibration_from_measurements(args.id, args.reference_count, args.reference_deg,
                                          args.positive_count, args.observed_min,
                                          args.observed_max, args.margin)
        config["joints"][str(args.id)] = c
        save_config(config, args.config)
        print(json.dumps(c, indent=2))
        return 0
    if cmd == "calibration-report":
        n = 0
        for sid, c in config["joints"].items():
            try:
                validate_calibration(c)
                n += 1
                angles = sorted(count_to_deg(c, p) for p in (c["safe_min_count"], c["safe_max_count"]))
                print(f"{sid:>2} {c['name']}: recorded, safe angle interval {angles[0]:.2f}..{angles[1]:.2f} deg")
            except ValueError:
                print(f"{sid:>2} {c['name']}: NOT RECORDED")
        print(f"Recorded {n}/12; physical verification is separate.")
        return 0
    if cmd == "preview":
        c = config["joints"][str(args.id)]
        print(f"ID {args.id}: {args.deg} deg -> {deg_to_count(c, args.deg)} counts (NO HARDWARE WRITE)")
        return 0
    if not args.port:
        parser.error("--port is required for hardware commands")
    if cmd == "status" and (args.samples < 1 or args.interval < 0.05):
        parser.error("Use positive samples and interval >= 0.05 s")
    if cmd == "jog":
        if not (1 <= args.max_temp_raw <= 255 and 1 <= args.min_voltage_raw <= 255
                and 1 <= args.max_current_raw <= 65535):
            parser.error("Raw thresholds out of register range")
        validate_calibration(config["joints"][str(args.id)])
    bus = Bus(args.port, args.baud)
    try:
        if cmd == "scan":
            expected = set(args.ids)
            found, missing, unexpected = set(), set(), set()
            for sid in (range(254) if args.all else sorted(expected)):
                try:
                    model = bus.ping(sid)
                    found.add(sid)
                    print(f"ID {sid}: PASS model={model}")
                except RuntimeError as exc:
                    if sid in expected:
                        print(f"ID {sid}: FAIL {exc}")
            missing = expected-found
            unexpected = found-expected
            print(f"Expected IDs found: {len(expected & found)}/{len(expected)}")
            print(f"Missing: {sorted(missing)}; unexpected: {sorted(unexpected)}")
            return int(bool(missing or unexpected))
        if cmd == "status":
            csv_file = None
            try:
                writer = None
                if args.csv:
                    args.csv.parent.mkdir(parents=True, exist_ok=True)
                    csv_file = args.csv.open("x", encoding="utf-8", newline="")
                for sample in range(args.samples):
                    for sid in dict.fromkeys(args.ids):
                        d = bus.feedback(sid)
                        print_feedback(d)
                        if csv_file:
                            if writer is None:
                                writer = csv.DictWriter(csv_file, fieldnames=list(d))
                                writer.writeheader()
                            writer.writerow(d)
                            csv_file.flush()
                    if sample+1 < args.samples:
                        time.sleep(args.interval)
            finally:
                if csv_file:
                    csv_file.close()
            return 0
        if cmd == "torque-off":
            require_confirmation("Robot and moving link supported; only selected servo physically connected.")
            bus.torque(args.id, False)
            print(f"ID {args.id} torque disabled. Link can now move under gravity.")
            return 0
        if cmd == "jog":
            run_jog(bus, args.id, config["joints"][str(args.id)], args.delta_deg,
                    args.max_temp_raw, args.min_voltage_raw, args.max_current_raw)
            return 0
    finally:
        bus.close()

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Interrupted. Verify torque state and use physical disconnect if necessary.", file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
