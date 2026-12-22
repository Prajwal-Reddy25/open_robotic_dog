#!/usr/bin/env python3
"""Supported sequential pose demonstration for OpenRoboticDog.

Place in commissioning/. Default is offline preview. --execute moves only one
joint at a time, releases it, and checks the final pose with every torque off.
Not a load-bearing, synchronized or walking controller. Never remove support.
"""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import commission as c
import guided_calibration as g
import pose_controller as pc

IDS = tuple(range(1, 13))
SPEED = 80                  # goal speed, encoder counts/s (nominal)
ACC = 5                     # existing low acceleration setting
FINAL_TOL = 16              # 1.40625 deg: coarse supported demonstration only
SEED_TOL = 3
POLL_S = 0.1


def write_goal(bus, sid, position):
    comm, err = bus.packet.WritePosEx(sid, position, SPEED, ACC)
    bus.check(comm, err, f"ID {sid}: position command")
    if bus.read(sid, 42, 2) != position:
        raise RuntimeError(f"ID {sid}: goal readback mismatch")


def read_firmware(d, limits, target):
    fw = {}
    for sid, goal in zip(IDS, target):
        b = d.bus(sid)
        lo, hi = b.read(sid, 9, 2), b.read(sid, 11, 2)
        env = limits[str(sid)]
        if not (c.count_valid(lo) and c.count_valid(hi) and lo < hi
                and b.read(sid, 30) == 1
                and lo <= goal <= hi
                and env["target_min_count"] <= goal <= env["target_max_count"]):
            raise RuntimeError(f"ID {sid}: firmware interval/resolution mismatch")
        fw[sid] = (max(lo, env["target_min_count"]),
                   min(hi, env["target_max_count"]))
    return fw


def snapshot(d, limits, fw, active=None, log=None, arming=None):
    """Check all twelve. During a verified seed write only the selected ID
    may transition from torque-off to torque-on. No other check is relaxed."""
    if active is not None and arming is not None:
        raise ValueError("Invalid snapshot state")
    result = {}
    for sid in IDS:
        f = d.bus(sid).feedback(sid)
        state = f["torque_raw"]
        expected = (0, 1) if sid == arming else (int(sid == active),)
        if log is not None:
            log({"event": "feedback", "stage": "arming" if arming is not None
                 else "motion" if active is not None else "all_off",
                 "expected_torque": list(expected), **f})
        if f["id"] != sid:
            raise RuntimeError(f"ID {sid}: feedback ID mismatch")
        if state not in expected:
            raise RuntimeError(
                f"ID {sid}: torque={state}, expected={expected}; "
                f"mode={f['mode_raw']}, status={f['status_raw']}")
        try:
            # Expected state above is strict for all other IDs; passing the
            # observed state here is safe ONLY after checking membership.
            pc.check_feedback(f, limits, state)
        except RuntimeError as exc:
            raise RuntimeError(
                f"{exc}; mode={f['mode_raw']}, torque={state}, "
                f"status={f['status_raw']}, position={f['position_count']}, "
                f"voltage_raw={f['voltage_raw']}, temp={f['temperature_raw']}, "
                f"current_raw={f['current_raw']}, load_raw={f['load_raw']}") from exc
        if not fw[sid][0] <= f["position_count"] <= fw[sid][1]:
            raise RuntimeError(f"ID {sid}: outside live firmware/target interval")
        result[sid] = f
    return result


def arm_at_actual(d, sid, start, limits, fw, log):
    """After ARM, verify a current-position seed before any travel command."""
    b = d.bus(sid)
    f = snapshot(d, limits, fw, log=log)[sid]
    if abs(f["position_count"] - start) > SEED_TOL:
        raise RuntimeError(f"ID {sid}: starting position changed")
    write_goal(b, sid, start)
    log({"event": "seed_written", "id": sid, "verified_goal": start})
    # Some servos enable torque after accepting the goal. Do not compare
    # a stale register read with a later feedback sample during this transition.
    f = snapshot(d, limits, fw, log=log, arming=sid)[sid]
    if abs(f["position_count"] - start) > SEED_TOL:
        raise RuntimeError(f"ID {sid}: moved during arming")
    if f["torque_raw"] == 0:
        b.torque(sid, True)
    else:
        print(f"ID {sid:2}: torque enabled by verified seed write")
    f = snapshot(d, limits, fw, active=sid, log=log)[sid]
    if abs(f["position_count"] - start) > SEED_TOL:
        raise RuntimeError(f"ID {sid}: moved during arming")
    log({"event": "armed", "id": sid, "position": f["position_count"]})


def move_one(d, sid, goal, limits, fw, log):
    f = snapshot(d, limits, fw, log=log)[sid]
    start = f["position_count"]
    if abs(goal - start) <= FINAL_TOL:
        print(f"ID {sid:2}: already near target ({start} / {goal})")
        log({"event": "joint_already_near", "id": sid,
             "actual": start, "target": goal})
        return
    b = d.bus(sid)
    print(f"ID {sid:2}: {start} -> {goal}", flush=True)
    log({"event": "joint_start", "id": sid, "start": start, "target": goal})
    try:
        arm_at_actual(d, sid, start, limits, fw, log)
        write_goal(b, sid, goal)
        log({"event": "travel_command", "id": sid, "target": goal})
        deadline = time.monotonic() + abs(goal - start) / SPEED + 8.0
        progress_time, best = time.monotonic(), abs(goal - start)
        stable = 0
        while time.monotonic() < deadline:
            f = snapshot(d, limits, fw, active=sid, log=log)[sid]
            position = f["position_count"]
            if not min(start, goal) - FINAL_TOL <= position <= max(start, goal) + FINAL_TOL:
                raise RuntimeError(f"ID {sid}: unexpected travel direction/overshoot")
            error = abs(goal - position)
            if error < best - 1:
                best, progress_time = error, time.monotonic()
            if error <= FINAL_TOL and f["moving_raw"] == 0:
                stable += 1
                if stable >= 3:
                    print(f"ID {sid:2}: reached {position}; error={error}")
                    log({"event": "joint_reached", "id": sid,
                         "target": goal, "actual": position, "error": error})
                    return
            else:
                stable = 0
            if error > FINAL_TOL and time.monotonic() - progress_time > 3.0:
                raise RuntimeError(f"ID {sid}: no progress; error={error} counts")
            time.sleep(POLL_S)
        raise RuntimeError(f"ID {sid}: target not reached before timeout")
    finally:
        original = sys.exc_info()[1]
        try:
            b.torque(sid, False)
            # Read all torque states before another joint can be armed.
            for other in IDS:
                if d.bus(other).read(other, c.TORQUE) != 0:
                    raise RuntimeError(f"ID {other}: torque-off not confirmed")
        except Exception as cleanup:
            # Preserve the initial fault rather than masking it with a
            # cleanup exception. execute() still attempts to release all IDs.
            if original is not None:
                raise RuntimeError(f"{original}; cleanup: {cleanup}") from cleanup
            raise


def execute(d, target, limits, fw, name, log):
    """Call only after independent support, protected power, and path review."""
    success = False
    try:
        for sid, goal in zip(IDS, target):
            move_one(d, sid, goal, limits, fw, log)
        time.sleep(0.5)
        final = snapshot(d, limits, fw, log=log)
        print("\nFinal position check (all torque OFF):")
        errors = []
        for sid, goal in zip(IDS, target):
            pos = final[sid]["position_count"]
            err = abs(goal - pos)
            errors.append(err)
            print(f"ID {sid:2}: target={goal:4} actual={pos:4} "
                  f"error={err:3} {'PASS' if err <= FINAL_TOL else 'REVIEW'}")
        success = max(errors) <= FINAL_TOL
        log({"event": "final_result", "pose": name, "within_tolerance": success,
             "target": target, "actual": [final[s]["position_count"] for s in IDS],
             "errors": errors, "all_torque_off": True, "loaded_validation": False})
    finally:
        # Also release every ID if communication or a goal write failed.
        if not pc.stop_all(d, IDS):
            raise RuntimeError("Torque-off not confirmed; use physical disconnect")
    if not success:
        print("REVIEW: released joints drifted; fixture did not retain the pose.")
        return 2
    print("Supported pose reached and retained within provisional tolerance.")
    print("Keep all mechanical support in place; this is not self-supported standing/crouching.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pose", choices=("crouch", "stand"), nargs="?", default="crouch")
    parser.add_argument("--execute", action="store_true", help="Supported powered trial")
    parser.add_argument("--a", default="/dev/ttyACM0")
    parser.add_argument("--b", default="/dev/ttyACM1")
    args = parser.parse_args()
    poses, limits, models, hashes = pc.load_data(pc.DEFAULT_WRAP, pc.DEFAULT_REPORT, None)
    target = pc.validate_vector(poses[args.pose], limits)
    print("Taught", args.pose, "target:", target)
    print(f"Sequential single-joint movement v2; tolerance={FINAL_TOL} counts.")
    if not args.execute:
        print("Offline preview only. No hardware connection.")
        return 0

    print("Supported trial only: body AND links independently supported,")
    print("fixture retains released joints but does not obstruct the moving joint.")
    print("Both power paths must be verified protected/rated; monitor branch current.")
    print("Review clearance for one joint at a time; physical disconnect reachable.")
    d = g.Dual(args.a, args.b, 1000000)
    try:
        if d.verify(IDS) != models:
            raise RuntimeError("Servo model map changed")
        fw = read_firmware(d, limits, target)
        initial = snapshot(d, limits, fw)
        print("\nCurrent -> target (counts):")
        for sid, goal in zip(IDS, target):
            print(f"ID {sid:2}: {initial[sid]['position_count']:4} -> {goal:4}")
        if input("Supported setup and protected power verified; start [y/N]: ").strip().lower() not in ("y", "yes", "arm"):
            print("Cancelled; no motion commands sent.")
            return 1
        fresh = snapshot(d, limits, fw)
        if any(abs(fresh[s]["position_count"] - initial[s]["position_count"]) > SEED_TOL
               for s in IDS):
            raise RuntimeError("Pose changed during confirmation")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        path = Path(__file__).resolve().parent / "logs" / f"sequential_{args.pose}_{stamp}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as out:
            def log(record):
                out.write(json.dumps({"utc": datetime.now(timezone.utc).isoformat(),
                                      **record}, allow_nan=False) + "\n")
                out.flush()
            log({"event": "prearm", "source_hashes": hashes, "pose": args.pose,
                 "target": target, "initial": [fresh[s]["position_count"] for s in IDS],
                 "mode": "supported_sequential_one_active_servo"})
            try:
                return execute(d, target, limits, fw, args.pose, log)
            except BaseException as exc:
                log({"event": "aborted", "reason": str(exc)})
                raise
            finally:
                print("Telemetry:", path)
    finally:
        d.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Exception, KeyboardInterrupt) as exc:
        print("STOP:", str(exc) or "Interrupted", file=sys.stderr)
        print("Keep support in place. If torque state is uncertain, disconnect power.",
              file=sys.stderr)
        sys.exit(1)
