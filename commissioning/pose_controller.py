#!/usr/bin/env python3
"""Teach, plan and (after documented release) execute supported encoder poses.

Offline preview is the default. No EEPROM writes. No unsupported/loaded standing.
Requires commission.py, guided_calibration.py, quick_calibration.py, teach_poses.py.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import time
from pathlib import Path

import commission as c
import guided_calibration as g
import quick_calibration as quick
import teach_poses as teach

HERE = Path(__file__).resolve().parent
DEFAULT_WRAP = HERE / "logs/quickcal_20261221T034341_274986Z/wrap_analysis.json"
DEFAULT_REPORT = HERE / "logs/teachposes_20261221T042751_863861Z/pose_report.json"
IDS = tuple(c.MAPPING)
NAMES = ("stand", "crouch", "sit")
# Provisional software criteria for supported testing only.
START_TOL = 8
FOLLOW_TOL = 40
FINAL_TOL = 8
MAX_STEP = 6
HW_MIN_DURATION = 30.0
HW_HZ = 10
REQUIRED_EVIDENCE = (
    "all_12_individual_bidirectional_tests_passed",
    "external_current_monitoring_and_hardware_protection_verified",
    "power_branch_peak_current_and_wiring_verified",
    "physical_disconnect_tested",
    "supported_start_goal_and_continuous_path_reviewed",
    "current_feedback_and_servo_register_map_verified",
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_new(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")


def validate_vector(values, limits, target=True):
    if len(values) != len(IDS) or not all(c.count_valid(v) for v in values):
        raise ValueError("Expected 12 valid raw position counts")
    prefix = "target" if target else "review"
    for sid, v in zip(IDS, values):
        e = limits[str(sid)]
        if not e[f"{prefix}_min_count"] <= v <= e[f"{prefix}_max_count"]:
            raise ValueError(f"ID {sid}: count {v} outside {prefix} interval")
    return list(values)


def pose_from_frames(pose, limits):
    measured = teach.summarize(pose["frames"], limits)
    if not all(v["candidate"] for v in measured.values()):
        raise ValueError("Pose contains unstable or out-of-interval samples")
    if measured != pose["summary"]:
        raise ValueError("Stored pose summary does not match raw frames")
    return validate_vector([measured[str(s)]["median_count"] for s in IDS], limits)


def load_data(wrap_path, report_path, sit_path=None):
    limits, wd = teach.load_envelopes(wrap_path)
    r = read_json(report_path)
    if (r.get("schema_version") != 1
            or r.get("type") != "teach_pose_evidence_not_controller_config"
            or r.get("state") != "CAPTURE_COMPLETE"
            or r.get("wrap_analysis_sha256") != wd
            or r.get("limits") != limits
            or r.get("evaluation", {}).get("all_snapshots_candidate") is not True
            or set(r.get("poses", {})) != {"stand", "crouch", "stand_return"}):
        raise ValueError("Expected complete matching successful teach-pose report")
    # Re-evaluate the return snapshot as well but do not claim physical repeatability.
    p = {n: pose_from_frames(r["poses"][n], limits) for n in ("stand", "crouch", "stand_return")}
    p.pop("stand_return")
    models = r.get("model_numbers", {})
    if set(models) != set(map(str, IDS)):
        raise ValueError("Source model ID mapping incomplete")
    pd = sha(report_path)
    sd = None
    if sit_path and Path(sit_path).exists():
        s = read_json(sit_path)
        if (s.get("type") != "supported_sit_candidate"
                or s.get("schema_version") != 1
                or s.get("wrap_sha256") != wd
                or s.get("pose_report_sha256") != pd
                or s.get("model_numbers") != models):
            raise ValueError("Sit capture source mismatch")
        p["sit"] = pose_from_frames(s["pose"], limits)
        sd = sha(sit_path)
    return p, limits, models, {"wrap_sha256": wd, "pose_report_sha256": pd, "sit_sha256": sd}


def plan(start, goal, limits, duration=5.0, hz=20):
    if (not math.isfinite(duration) or not 1 <= duration <= 300
            or not isinstance(hz, int) or not 1 <= hz <= 50):
        raise ValueError("Use duration 1..300 s and integer frequency 1..50 Hz")
    a, b = validate_vector(start, limits), validate_vector(goal, limits)
    steps = math.ceil(duration * hz)
    result = []
    for k in range(steps+1):
        u = k / steps
        s = u**3 * (10 + u*(-15 + 6*u))
        p = [round(x+s*(y-x)) for x,y in zip(a,b)]
        validate_vector(p, limits)
        result.append((duration*u, p))
    return result


def max_step(rows):
    return max(abs(x-y) for (_,a),(_,b) in zip(rows, rows[1:]) for x,y in zip(a,b))


def write_plan(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as f:
        w=csv.writer(f)
        w.writerow(["elapsed_s"] + [f"id_{i}" for i in IDS])
        for t,p in rows:
            w.writerow([f"{t:.6f}", *p])


def choose(poses, name):
    if name not in poses:
        raise ValueError(f"No measured {name} pose; run teach-sit if required")
    return poses[name]


def teach_sit(args, limits, models, hashes):
    if args.sit.exists():
        raise ValueError("Sit report already exists; choose a different --sit path")
    d = g.Dual(args.a, args.b, args.baud)
    try:
        if d.verify(IDS) != models:
            raise RuntimeError("Servo model mapping changed")
        g.check_all_released(d)
        print("Support body AND links independently; protected power and disconnect required.")
        print("Arrange a modest supported sitting geometry. Never force hard stops or resisting gears.")
        print("All servos remain torque-off. This command sends reads only.")
        if input("Type READY when verified: ").strip() != "READY":
            return 1
        g.check_all_released(d)
        if input("Let settle, press ENTER (or STOP): ").strip():
            return 1
        frames = []
        for _ in range(teach.SAMPLES):
            frames.append(quick.read_frame(d))
            time.sleep(.06)
        summary = teach.summarize(frames, limits)
        data = {"schema_version":1, "type":"supported_sit_candidate", "utc":c.utc_now(),
                "wrap_sha256":hashes["wrap_sha256"],"pose_report_sha256":hashes["pose_report_sha256"],
                "model_numbers":models, "pose":{"frames":frames,"summary":summary},
                "physical_validation":"NOT_RUN"}
        write_new(args.sit,data)
        for sid in IDS:
            v=summary[str(sid)]
            print(f"ID {sid:2} {c.MAPPING[sid]:10} {v['median_count']:5} "
                  f"{'CANDIDATE' if v['candidate'] else 'REVIEW'}")
        print("Saved:",args.sit)
        if not all(v["candidate"] for v in summary.values()):
            print("REVIEW: keep evidence; choose a new file for a shallower pose, not wider limits.")
            return 1
        return 0
    finally:
        d.close()


def identity(hashes, start, target, duration):
    return {**hashes, "from":start, "to":target, "duration":duration, "frequency":HW_HZ}


def validate_release(path, ident):
    d = read_json(path)
    if d.get("type") != "supported_motion_release" or d.get("identity") != ident:
        raise ValueError("Release does not match this specific trajectory and source hashes")
    if set(d.get("evidence", {})) != set(REQUIRED_EVIDENCE):
        raise ValueError("Incomplete verification evidence list")
    for item in REQUIRED_EVIDENCE:
        entry = d["evidence"][item]
        if (not isinstance(entry, dict) or entry.get("verified") is not True
                or not isinstance(entry.get("record"),str)
                or not entry["record"].strip()):
            raise ValueError(f"Verification pending: {item}")
        record = Path(entry["record"])
        if not record.is_absolute():
            record = Path(path).resolve().parent / record
        if not record.is_file() or record.stat().st_size == 0:
            raise ValueError(f"Evidence file missing or empty: {item}")
    if not isinstance(d.get("reviewed_by"),str) or not d["reviewed_by"].strip():
        raise ValueError("Reviewer not recorded")
    # This is an administrative gate, NOT independent proof of safety.
    return d


def check_feedback(f, limits, expected_torque, expected=None):
    sid=f["id"]
    e=limits[str(sid)]
    if f["mode_raw"] != 0 or f["torque_raw"] != expected_torque or f["status_raw"] != 0:
        raise RuntimeError(f"ID {sid}: position mode, torque, or fault status unexpected")
    if not e["review_min_count"] <= f["position_count"] <= e["review_max_count"]:
        raise RuntimeError(f"ID {sid}: feedback outside review envelope")
    if not 115 <= f["voltage_raw"] <= 126 or f["temperature_raw"] >= 45:
        raise RuntimeError(f"ID {sid}: voltage/temperature guard")
    if (f["current_raw"] & 0x7fff) >= 100 or (f["load_raw"] & 0x03ff) >= 200:
        raise RuntimeError(f"ID {sid}: motor feedback current/duty guard")
    if expected is not None and abs(f["position_count"]-expected) > FOLLOW_TOL:
        raise RuntimeError(f"ID {sid}: following error exceeded provisional guard")


def get_feedback(d, limits, torque, expected=None, log=None):
    result=[]
    for i,sid in enumerate(IDS):
        f=d.bus(sid).feedback(sid)
        if log is not None:
            log.write(json.dumps(f,allow_nan=False)+"\n")
            log.flush()
        check_feedback(f,limits,torque,None if expected is None else expected[i])
        result.append(f)
    return result


def positions(feedback):
    return [f["position_count"] for f in feedback]


def close_to(a,b,tol):
    return len(a)==len(b) and all(abs(x-y)<=tol for x,y in zip(a,b))


def stop_all(d, attempted):
    errors=[]
    for sid in reversed(list(attempted)):
        try:
            d.bus(sid).torque(sid,False)
        except Exception as exc:
            errors.append(f"ID {sid}: {exc}")
    if errors:
        print("CRITICAL: torque-off acknowledgement failure; use physical disconnect:",errors)
        return False
    return True


def execute(args, poses, limits, models, hashes):
    if args.duration < HW_MIN_DURATION:
        raise ValueError("Supported hardware trial requires at least 30 s")
    a,b=choose(poses,args.source),choose(poses,args.target)
    reviewed=plan(a,b,limits,args.duration,HW_HZ)
    if max_step(reviewed)>MAX_STEP:
        raise ValueError("Increase duration; reviewed maximum step >6 counts")
    ident=identity(hashes,args.source,args.target,args.duration)
    validate_release(args.approval,ident)
    # Release verification above takes place before serial ports are opened.
    d=g.Dual(args.a,args.b,args.baud)
    attempted=[]
    failed_disable=False
    try:
        if d.verify(IDS)!=models:
            raise RuntimeError("Servo model map differs from captured pose")
        # Factory configured angle limits must contain BOTH taught endpoints.
        for sid,x,y in zip(IDS,a,b):
            bus=d.bus(sid)
            lo,hi=bus.read(sid,9,2),bus.read(sid,11,2)
            if not (c.count_valid(lo) and c.count_valid(hi) and lo<hi
                    and lo<=min(x,y)<=max(x,y)<=hi and bus.read(sid,30)==1):
                raise RuntimeError(f"ID {sid}: firmware bounds/resolution need review")
        f=get_feedback(d,limits,0)
        if not close_to(positions(f),a,START_TOL) or any(x["moving_raw"]!=0 for x in f):
            raise RuntimeError("Current supported geometry does not match reviewed source pose")
        print("SUPPORTED, UNLOADED trial only. Do not remove independent body/link support.")
        print("External current monitoring, branch protection, physical disconnect and reviewed path must be in place.")
        if input("Type SUPPORTED ARM after all conditions are verified: ").strip()!="SUPPORTED ARM":
            return 1
        f=get_feedback(d,limits,0)
        actual=validate_vector(positions(f),limits)
        if not close_to(actual,a,START_TOL) or any(x["moving_raw"]!=0 for x in f):
            raise RuntimeError("Start changed after confirmation")
        for sid,x,y in zip(IDS,actual,b):
            bus=d.bus(sid)
            lo,hi=bus.read(sid,9,2),bus.read(sid,11,2)
            if not lo<=min(x,y)<=max(x,y)<=hi:
                raise RuntimeError(f"ID {sid}: actual start outside firmware travel")
        rows=plan(actual,b,limits,args.duration,HW_HZ)
        if max_step(rows)>MAX_STEP:
            raise RuntimeError("Actual start makes trajectory step too large")
        evidence=args.output
        evidence.parent.mkdir(parents=True,exist_ok=True)
        with evidence.open("x",encoding="utf-8") as log:
            log.write(json.dumps({"event":"prearm","identity":ident,"actual_start":actual,"target":b})+"\n")
            log.flush()
            # After ARM, seed and verify each joint at its actual position.
            for sid,p in zip(IDS,actual):
                attempted.append(sid)
                c.arm_at_present(d.bus(sid), sid, p,
                    lambda f: check_feedback(f,limits,f["torque_raw"],p))
            get_feedback(d,limits,1,actual,log)
            last=actual
            start=time.monotonic()
            for t,goal in rows[1:]:
                sleep=start+t-time.monotonic()
                if sleep>0:
                    time.sleep(sleep)
                if time.monotonic()-(start+t)>.15:
                    raise RuntimeError("Timing overrun; do not skip or catch up commands")
                get_feedback(d,limits,1,last,log)
                if time.monotonic()-(start+t)>.15:
                    raise RuntimeError("Feedback deadline overrun before write")
                for sid,old,new in zip(IDS,last,goal):
                    if old!=new:
                        d.bus(sid).goal(sid,new)
                last=goal
            deadline=time.monotonic()+3.0
            reached=False
            while time.monotonic()<deadline:
                f=get_feedback(d,limits,1,b,log)
                if close_to(positions(f),b,FINAL_TOL) and all(x["moving_raw"]==0 for x in f):
                    reached=True
                    break
                time.sleep(.1)
            if not reached:
                raise RuntimeError("Final target not within provisional 8-count tolerance")
            log.write(json.dumps({"event":"target_reached","physical_loaded_validation":"NOT_RUN"})+"\n")
            print("Supported target reached within provisional tolerance; torque will be disabled.")
    finally:
        try:
            if attempted and not stop_all(d,attempted):
                failed_disable=True
        finally:
            d.close()
        if failed_disable:
            raise RuntimeError("Torque-disable acknowledgement failed; use verified physical disconnect")
    print("Keep mechanical support in place. This trial does not demonstrate self-supported standing.")
    return 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wrap",type=Path,default=DEFAULT_WRAP)
    p.add_argument("--report",type=Path,default=DEFAULT_REPORT)
    p.add_argument("--sit",type=Path,default=DEFAULT_REPORT.parent/"sit_pose.json")
    p.add_argument("--a",default="/dev/ttyACM0")
    p.add_argument("--b",default="/dev/ttyACM1")
    p.add_argument("--baud",type=int,default=1000000)
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("list")
    sub.add_parser("teach-sit")
    for cmd in ("plan","review","move"):
        q=sub.add_parser(cmd)
        q.add_argument("--from",dest="source",required=True,choices=NAMES)
        q.add_argument("--to",dest="target",required=True,choices=NAMES)
        q.add_argument("--duration",type=float,default=5.0 if cmd=="plan" else HW_MIN_DURATION)
        q.add_argument("--output",type=Path,required=True)
        if cmd=="plan":
            q.add_argument("--hz",type=int,default=20)
        if cmd=="move":
            q.add_argument("--approval",type=Path,required=True)
    args=p.parse_args()
    try:
        needs_sit = (
            args.cmd in ("plan", "review", "move")
            and "sit" in (args.source, args.target)
        )
        poses,limits,models,hashes=load_data(
            args.wrap,args.report,args.sit if needs_sit else None
        )
        if args.cmd=="list":
            sit_message = "NOT TAUGHT"
            if args.sit.exists():
                try:
                    listed,_,_,_=load_data(
                        args.wrap,args.report,args.sit
                    )
                    poses["sit"] = listed["sit"]
                except (ValueError,TypeError,KeyError,OSError) as exc:
                    sit_message = f"REVIEW: {exc}"
            for name in NAMES:
                print(name,poses.get(
                    name,sit_message if name=="sit" else "NOT TAUGHT"
                ))
            print("Candidate snapshots only; physical verification separate.")
            return 0
        if args.cmd=="teach-sit":
            return teach_sit(args,limits,models,hashes)
        if args.cmd=="move":
            return execute(args,poses,limits,models,hashes)
        rows=plan(choose(poses,args.source),choose(poses,args.target),limits,args.duration,
                  args.hz if args.cmd=="plan" else HW_HZ)
        if args.cmd=="review":
            if args.duration<HW_MIN_DURATION or max_step(rows)>MAX_STEP:
                raise ValueError("Increase supported duration; minimum 30 s/max 6 counts per point")
            write_new(args.output,{"type":"supported_motion_release",
                                  "identity":identity(hashes,args.source,args.target,args.duration),
                                  "reviewed_by":"","evidence":{k:{"verified":False,"record":""} for k in REQUIRED_EVIDENCE}})
            print("Pending release checklist saved; hardware remains blocked.")
        else:
            write_plan(args.output,rows)
            print(f"{len(rows)} points; max step {max_step(rows)} counts; interval check passed.")
            print("Offline plan only; not a collision/stability/actuation verification.")
        print("Saved:",args.output)
        return 0
    except (ValueError,TypeError,KeyError,OSError,RuntimeError,KeyboardInterrupt,EOFError) as exc:
        print("STOP:",str(exc) or "Interrupted")
        return 1

if __name__=="__main__":
    raise SystemExit(main())
