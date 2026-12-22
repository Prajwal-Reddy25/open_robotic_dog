#!/usr/bin/env python3
"""V4 supported servo-native profiled position motion. No EEPROM/broadcast writes.

One verified destination command per active joint per segment. Telemetry is
polled independently. Hardware disconnect is essential if the host/serial link
fails, because a servo-native goal may continue to execute without the host.
"""
from __future__ import annotations

import json
import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import commission as c
import guided_calibration as g
import pose_controller as pc
import crouch_robot as seq

IDS = tuple(range(1, 13))
HAA = (1, 4, 7, 10)
LEGS = {"fl": (1, 2, 3), "fr": (4, 5, 6), "rl": (7, 8, 9), "rr": (10, 11, 12)}
TOL, FOLLOW_TOL, SEED_TOL = 16, 40, 3
HZ, PERIOD = 10, 0.1
MAX_READ_RETRIES = 2
MAX_RUN_TRANSIENTS = 8
MAX_GROUP_RESTARTS = 1
MAX_RUN_RESTARTS = 2
MAX_CYCLE_S = 0.30
MAX_HAA_OFFSET = 120
# Nonzero raw position-mode speed caps; acceleration remains at the prior raw 5.
PROFILES = {1:80, 2:120, 3:160, 4:200, 5:240, 6:280}
MIN_SPEED = 20
TEMP_LIMIT = 45
TEMP_HARD_STOP = 50
TEMP_RECHECK_MAX_S = 0.15
MAX_TEMP_ANOMALIES = 2
PROGRESS_TIMEOUT = 1.25
_COMM = re.compile(r"communication=(-6|-7),\s*servo_error=0(?:\D|$)")


def transient(exc):
    return isinstance(exc, RuntimeError) and bool(_COMM.search(str(exc)))


class CommFault(RuntimeError):
    """Retryable transport failure; never a real servo fault or guard violation."""


class Motion:
    def __init__(self, dual, limits, fw, speed, log):
        self.d = dual
        self.limits, self.fw = limits, fw
        self.speed, self.log = speed, log
        self.transients = self.restarts = 0
        self.temp_history = {sid: [] for sid in IDS}
        self.temp_anomaly_ids = set()

    def note(self, exc, operation):
        self.transients += 1
        self.log({"event": "communication_error", "operation": operation,
                  "error": str(exc), "run_count": self.transients})
        print(f"  Communication issue ({self.transients}/{MAX_RUN_TRANSIENTS}): {exc}", flush=True)
        if self.transients > MAX_RUN_TRANSIENTS:
            raise RuntimeError("Run communication-error budget exhausted") from exc

    def read(self, fn, operation):
        # Retry ONLY reads (no motion side effect); never retry a servo error.
        for n in range(MAX_READ_RETRIES + 1):
            try:
                return fn()
            except Exception as exc:
                if not transient(exc):
                    raise
                self.note(exc, operation)
                if n == MAX_READ_RETRIES:
                    raise CommFault(str(exc)) from exc
                time.sleep(0.005)

    def write(self, fn, operation):
        # A missing/corrupt acknowledgement leaves command state uncertain.
        # Do not blindly resend a motion or enable command.
        try:
            return fn()
        except Exception as exc:
            if not transient(exc):
                raise
            self.note(exc, operation)
            raise CommFault(str(exc)) from exc

    def feedback(self, sid):
        return self.read(lambda: self.d.bus(sid).feedback(sid), f"feedback ID {sid}")

    def _checked_frame(self, f, sid, expected, check_temperature=True):
        if f["id"] != sid or f["torque_raw"] not in expected:
            raise RuntimeError(f"ID {sid}: torque/identity mismatch")
        if not isinstance(f["temperature_raw"], int) or not 0 <= f["temperature_raw"] <= 255:
            raise RuntimeError(f"ID {sid}: invalid temperature register")
        try:
            # The non-temperature pass is used ONLY to screen a suspect sample
            # before mandatory independent full-feedback rechecks. It is never
            # accepted as a healthy frame or added to temperature history.
            check = f if check_temperature else {**f, "temperature_raw": 0}
            pc.check_feedback(check, self.limits, f["torque_raw"])
        except RuntimeError as exc:
            raise RuntimeError(f"{exc}; position={f['position_count']}, "
                               f"voltage_raw={f['voltage_raw']}, "
                               f"temperature_raw={f['temperature_raw']}, "
                               f"load_raw={f['load_raw']}, current_raw={f['current_raw']}, "
                               f"status={f['status_raw']}, torque={f['torque_raw']}") from exc
        if not self.fw[sid][0] <= f["position_count"] <= self.fw[sid][1]:
            raise RuntimeError(f"ID {sid}: outside live firmware/target envelope")

    def _temperature_checked(self, f, sid, expected, active, arming):
        temp = f["temperature_raw"]
        history = self.temp_history[sid]
        if temp < TEMP_LIMIT:
            self._checked_frame(f,sid,expected)
        else:
            # Large excursions and plausible gradual heating are HARD stops.
            # Only a single 45..49 C spike from a stable cool baseline may
            # be rechecked, and only twice in a run / once per individual ID.
            eligible = (TEMP_LIMIT <= temp < TEMP_HARD_STOP and len(history)==3
                        and max(history)<=39 and max(history)-min(history)<=2
                        and temp-max(history)>=8 and sid not in self.temp_anomaly_ids
                        and len(self.temp_anomaly_ids)<MAX_TEMP_ANOMALIES)
            if not eligible:
                self._checked_frame(f,sid,expected)  # raises the original guard
                raise RuntimeError("Temperature guard")
            self._checked_frame(f,sid,expected,check_temperature=False)
            self.log({"event":"temperature_suspect","id":sid,"raw_temperature":temp,
                      "prior_temperatures":list(history)})
            begin=time.monotonic()
            probes=[]
            try:
                for _ in range(2):
                    # No communication retries here: a suspect hot joint needs
                    # two immediately available, genuinely healthy fresh frames.
                    q=self.d.bus(sid).feedback(sid)
                    self.log({"event":"temperature_recheck","active":sorted(active),
                              "arming":arming, **q})
                    self._checked_frame(q,sid,expected)
                    if (q["temperature_raw"]>39 or
                            abs(q["temperature_raw"]-history[-1])>2 or
                            abs(q["position_count"]-f["position_count"])>1.5*PROFILES[self.speed]*TEMP_RECHECK_MAX_S+TOL or
                            time.monotonic()-begin>TEMP_RECHECK_MAX_S):
                        raise RuntimeError("recheck not close to the cool baseline or too slow")
                    probes.append(q)
            except Exception as exc:
                raise RuntimeError(f"ID {sid}: temperature {temp} C could not be safely rejected: {exc}") from exc
            self.temp_anomaly_ids.add(sid)
            self.log({"event":"temperature_anomaly_rejected","id":sid,
                      "raw_temperature":temp,"rechecks":[q["temperature_raw"] for q in probes]})
            print(f"  ID {sid}: isolated {temp} C sample; two fresh cool readings verified.",flush=True)
            f=probes[-1]
        history.append(f["temperature_raw"])
        del history[:-3]
        return f

    def snapshot(self, active=(), arming=None, reference=None, track_active=True):
        active=set(active)
        result={}
        for sid in IDS:
            f=self.feedback(sid)
            expected=(0,1) if sid==arming else (int(sid in active),)
            self.log({"event":"feedback","active":sorted(active),"arming":arming,
                      "expected_torque":list(expected),**f})
            if reference is not None and (track_active or sid not in active):
                t=SEED_TOL if sid==arming else FOLLOW_TOL if sid in active else TOL
                if abs(f["position_count"]-reference[sid-1])>t:
                    raise RuntimeError(f"ID {sid}: raw following/fixture error exceeds {t}")
            f=self._temperature_checked(f,sid,expected,active,arming)
            if reference is not None and (track_active or sid not in active):
                err=abs(f["position_count"]-reference[sid-1])
                tol=SEED_TOL if sid==arming else FOLLOW_TOL if sid in active else TOL
                if err>tol:
                    raise RuntimeError(f"ID {sid}: following/fixture error {err} > {tol}")
            result[sid]=f
        return result

    def goal(self, sid, count, speed=None):
        b=self.d.bus(sid)
        if not self.fw[sid][0]<=count<=self.fw[sid][1]:
            raise RuntimeError(f"ID {sid}: target out of bounds")
        speed=PROFILES[self.speed] if speed is None else speed
        if not 1<=speed<=PROFILES[self.speed]:
            raise RuntimeError("Invalid native speed")
        def send():
            comm,err=b.packet.WritePosEx(sid,count,speed,seq.ACC)
            b.check(comm,err,f"ID {sid}: position command")
        self.write(send,f"goal ID {sid}")
        actual=self.read(lambda:b.read(sid,42,2),f"goal readback ID {sid}")
        if actual!=count:
            raise RuntimeError(f"ID {sid}: goal readback mismatch ({actual} != {count})")

    def release(self, sid):
        """Torque-off is idempotent and can be retried if acknowledgement is lost."""
        b = self.d.bus(sid)
        for n in range(MAX_READ_RETRIES + 1):
            try:
                b.torque(sid, False)
                if b.read(sid, c.TORQUE) != 0:
                    raise RuntimeError(f"ID {sid}: torque-off not confirmed")
                return
            except Exception as exc:
                if not transient(exc) or n == MAX_READ_RETRIES:
                    raise
                self.log({"event": "release_retry", "id": sid, "error": str(exc)})
                time.sleep(0.005)

    def release_all(self):
        failures = []
        for sid in reversed(IDS):
            try:
                self.release(sid)
            except Exception as exc:
                failures.append(f"ID {sid}: {exc}")
        if failures:
            self.log({"event": "release_failure", "failures": failures})
            raise RuntimeError("Torque-off uncertain; use physical disconnect: " + "; ".join(failures))
        self.log({"event": "torque_off_verified", "ids": list(IDS)})

    def arm(self, moving, start):
        active = set()
        for sid in moving:
            before = self.snapshot(active=active, reference=start)[sid]
            if abs(before["position_count"] - start[sid-1]) > SEED_TOL:
                raise RuntimeError(f"ID {sid}: starting count changed before arming")
            self.goal(sid, start[sid-1])
            f = self.snapshot(active=active, arming=sid, reference=start)[sid]
            if f["torque_raw"] == 0:
                self.write(lambda: self.d.bus(sid).torque(sid, True), f"enable ID {sid}")
            active.add(sid)
            f = self.snapshot(active=active, reference=start)[sid]
            if abs(f["position_count"] - start[sid-1]) > SEED_TOL:
                raise RuntimeError(f"ID {sid}: moved during arming")
        return active

    def group(self, goal, group, expected, kind="gait"):
        """Verified destination once per joint; servo performs the velocity ramp."""
        expected=list(expected)
        for attempt in range(MAX_GROUP_RESTARTS+1):
            start=positions(self.snapshot(reference=expected))
            moving=tuple(s for s in group if abs(start[s-1]-goal[s-1])>TOL)
            if not moving:
                for s in group:
                    expected[s-1]=goal[s-1]
                self.snapshot(reference=expected)
                return expected
            target=list(start)
            for s in moving:
                target[s-1]=goal[s-1]
            speeds,nominal=native_plan(start,target,self.limits,self.fw,self.speed)
            print(f"  IDs {moving}: native profile ~{nominal:.1f} s + ramp/settle, speeds={speeds}",flush=True)
            self.log({"event":"group_start","ids":list(moving),"start":start,"goal":target,
                      "attempt":attempt+1,"nominal_travel_s":nominal,"speed_raw":speeds,
                      "acceleration_raw":seq.ACC,"drive":"native"})
            issued=set()
            last=list(start)
            last_t=time.monotonic()
            try:
                active=self.arm(moving,start)
                last_t=time.monotonic()
                # Per-joint acknowledged writes, not broadcast. Distances are
                # velocity-scaled for approximate concurrent arrival; serial
                # command skew and acceleration differences are not guaranteed zero.
                dispatch=time.monotonic()
                for sid in moving:
                    if time.monotonic()-dispatch>MAX_CYCLE_S:
                        raise RuntimeError("Native command dispatch stalled")
                    issued.add(sid)  # acknowledgement can be lost after execution
                    self.goal(sid,target[sid-1],speeds[sid])
                    self.log({"event":"native_goal","id":sid,"target":target[sid-1],
                              "speed_raw":speeds[sid],"acceleration_raw":seq.ACC})
                if time.monotonic()-dispatch>MAX_CYCLE_S:
                    raise RuntimeError("Native command dispatch stalled")
                deadline=time.monotonic()+nominal+4.0
                best={s:abs(start[s-1]-target[s-1]) for s in moving}
                progress={s:time.monotonic() for s in moving}
                stable=0
                while time.monotonic()<deadline:
                    cycle=time.monotonic()
                    if cycle-last_t>MAX_CYCLE_S:
                        raise RuntimeError("Native feedback gap exceeded")
                    f=self.snapshot(active=active,reference=start,track_active=False)
                    now=time.monotonic()
                    if now-cycle>MAX_CYCLE_S or now-last_t>2*MAX_CYCLE_S:
                        raise RuntimeError("Native feedback cycle stalled")
                    dt=max(0.0,now-last_t)
                    good=True
                    for sid in moving:
                        i=sid-1
                        pos=f[sid]["position_count"]
                        err=abs(pos-target[i])
                        if not min(start[i],target[i])-TOL<=pos<=max(start[i],target[i])+TOL:
                            raise RuntimeError(f"ID {sid}: left native trajectory corridor")
                        if abs(pos-last[i])>1.5*speeds[sid]*dt+TOL:
                            raise RuntimeError(f"ID {sid}: unexpected travel rate")
                        if err>best[sid]+TOL:
                            raise RuntimeError(f"ID {sid}: moved away from native destination")
                        if err<best[sid]-1:
                            best[sid],progress[sid]=err,now
                        if err>TOL and now-progress[sid]>PROGRESS_TIMEOUT:
                            raise RuntimeError(f"ID {sid}: native motion not progressing")
                        good &= err<=TOL and f[sid]["moving_raw"]==0
                    last=positions(f)
                    last_t=now
                    stable=stable+1 if good else 0
                    if stable>=3:
                        break
                    # Feedback polling only; no intermediate position writes.
                    time.sleep(max(0.0,PERIOD-(time.monotonic()-cycle)))
                else:
                    raise RuntimeError("Native motion settling timeout")
                for sid in reversed(moving):
                    self.release(sid)
                self.snapshot(reference=target)
                for sid in group:
                    expected[sid-1]=goal[sid-1]
                actual=positions(self.snapshot(reference=expected))
                error=max(abs(a-b) for a,b in zip(actual,expected))
                self.log({"event":"group_complete","ids":list(moving),"all_torque_off":True,
                          "max_error":error,"target":expected,"actual":actual})
                return expected
            except CommFault as exc:
                self.release_all()
                if attempt>=MAX_GROUP_RESTARTS or self.restarts>=MAX_RUN_RESTARTS:
                    raise RuntimeError(f"Communication recovery limit reached: {exc}") from exc
                fresh=positions(self.snapshot())
                dt=time.monotonic()-last_t
                if dt>1.0:
                    raise RuntimeError("Communication gap too long for automatic native recovery") from exc
                for sid in IDS:
                    i=sid-1
                    if sid in moving:
                        if not min(start[i],target[i])-TOL<=fresh[i]<=max(start[i],target[i])+TOL:
                            raise RuntimeError(f"ID {sid}: left interrupted native corridor")
                        allowance=(1.5*speeds[sid]*dt+TOL) if sid in issued else TOL
                        if abs(fresh[i]-last[i])>allowance:
                            raise RuntimeError(f"ID {sid}: unexpected travel after communication fault")
                        expected[i]=fresh[i]
                    elif abs(fresh[i]-expected[i])>TOL:
                        raise RuntimeError(f"ID {sid}: passive joint moved during comm recovery")
                self.restarts+=1
                self.log({"event":"group_recovery","ids":list(moving),"reason":str(exc),
                          "fresh_start":fresh,"resume_target":target,"restart_count":self.restarts})
                print("  Torque-off and fresh feedback verified; replanning remaining motion.",flush=True)
        raise AssertionError("Unreachable")


def positions(frames):
    return [frames[s]["position_count"] for s in IDS]


def native_plan(start,target,limits,fw,speed):
    """Validate both endpoints; a monotone raw-count segment stays in the interval.
    Collision clearance and actual firmware profiling require physical review.
    """
    pc.validate_vector(start,limits)
    pc.validate_vector(target,limits)
    for sid,a,b in zip(IDS,start,target):
        lo,hi=fw[sid]
        if not (lo<=a<=hi and lo<=b<=hi):
            raise RuntimeError(f"ID {sid}: native endpoint outside firmware/envelope")
    dist={s:abs(a-b) for s,a,b in zip(IDS,start,target) if a!=b}
    if not dist:
        return {},0.0
    longest=max(dist.values())
    cap=PROFILES[speed]
    speeds={s:min(cap,max(MIN_SPEED,round(cap*d/longest))) for s,d in dist.items()}
    return speeds,max(dist[s]/speeds[s] for s in speeds)


def groups(mode):
    if mode == "sequential":
        return [(s,) for s in IDS]
    if mode == "paired":
        return [
        (1, 10),  # FL + RR HAA
        (2, 11),  # FL + RR HFE
        (3, 12),  # FL + RR KFE
        (4, 7),   # FR + RL HAA
        (5, 8),   # FR + RL HFE
        (6, 9),   # FR + RL KFE
        ]
    if mode == "whole":
        # Never accidentally add HAA holding torque to the eight-axis group.
        return [(1,7),(4,10),tuple(s for s in IDS if s not in HAA)]
    raise ValueError(f"Unknown posture mode {mode}")


def provisional_fw(limits):
    return {s: (limits[str(s)]["target_min_count"], limits[str(s)]["target_max_count"])
            for s in IDS}


def check_start(actual, stand, crouch):
    """Allow mixed/incomplete poses, not arbitrary joint configurations."""
    off_haa = []
    for sid,a,b,p in zip(IDS,stand,crouch,actual):
        if sid in HAA:
            if abs(p-a) > MAX_HAA_OFFSET+TOL:
                raise RuntimeError(f"ID {sid}: outside supported lateral recovery corridor")
            if abs(p-a) > TOL:
                off_haa.append(sid)
        elif not min(a,b)-TOL <= p <= max(a,b)+TOL:
            raise RuntimeError(f"ID {sid}: outside taught stand/crouch recovery corridor")
    if len(off_haa) > 1:
        raise RuntimeError("Several HAA joints outside neutral; review/reposition torque-off")
    return off_haa


def plan_posture(actual, target, stand, crouch, mode):
    """Center any interrupted lateral swing first, then reach requested pose."""
    off = check_start(actual, stand, crouch)
    steps = []
    current = list(actual)
    for sid in off:
        current[sid-1] = stand[sid-1]
        steps.append(((sid,), list(current), "gait", f"Center HAA ID {sid}"))
    for group in groups(mode):
        for sid in group:
            current[sid-1] = target[sid-1]
        steps.append((group,list(current),"posture", f"Posture group {group}"))
    return steps


def validate_steps(start, steps, limits, fw, speed):
    current = list(start)
    for group,target,kind,label in steps:
        if any(current[s-1] != target[s-1] for s in IDS if s not in group):
            raise RuntimeError("Unexpected change outside selected group")
        native_plan(current,target,limits,fw,speed)
        current = list(target)


def run_steps(engine, initial, steps):
    expected = list(initial)
    for group,target,kind,label in steps:
        engine.log({"event":"phase_start","phase":label,"ids":list(group),"target":target})
        if any(abs(expected[s-1]-target[s-1]) > TOL for s in group):
            print(label,flush=True)
        expected = engine.group(target,group,expected,kind)
        engine.log({"event":"phase_complete","phase":label,"ids":list(group),"target":target,"all_torque_off":True})
    return expected


def yes(prompt):
    return input(prompt+" [y/N]: ").strip().lower() in ("y","yes")


def add_options(parser, default_mode, modes):
    parser.add_argument("--mode", choices=modes, default=default_mode)
    parser.add_argument("--speed", choices=tuple(PROFILES), type=int, default=3,
                        help="Native speed profile 1..6 (default 3, 5/6 are faster candidates)")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--a", default="/dev/ttyACM0")
    parser.add_argument("--b", default="/dev/ttyACM1")


def launch(args, poses, limits, models, hashes, make_steps, run_name, meta):
    """One read-only preflight and one case-insensitive confirmation per run."""
    d = g.Dual(args.a,args.b,1000000)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    path = Path(__file__).resolve().parent/"logs"/f"{run_name}_{stamp}.jsonl"
    try:
        # Retry model and limit reads in bounded fashion before motion.
        pre = Motion(d,limits,provisional_fw(limits),args.speed,lambda r:None)
        live_models = {str(s):pre.read(lambda s=s:d.bus(s).ping(s),f"ping ID {s}") for s in IDS}
        if live_models != models:
            raise RuntimeError("Servo model/bus mapping changed")
        fw = {}
        for s in IDS:
            b = d.bus(s)
            lo = pre.read(lambda:b.read(s,9,2),f"firmware min ID {s}")
            hi = pre.read(lambda:b.read(s,11,2),f"firmware max ID {s}")
            res = pre.read(lambda:b.read(s,30),f"resolution ID {s}")
            if not c.count_valid(lo) or not c.count_valid(hi) or lo>=hi or res!=1:
                raise RuntimeError(f"ID {s}: firmware limits/resolution invalid")
            fw[s] = (max(lo,pre.fw[s][0]),min(hi,pre.fw[s][1]))
            if fw[s][0]>=fw[s][1]:
                raise RuntimeError(f"ID {s}: no live target range")
        pre.fw = fw
        initial = positions(pre.snapshot())
        steps = make_steps(initial)
        validate_steps(initial,steps,limits,fw,args.speed)
        print("Live starting counts:",initial)
        print("Support body AND links independently; fixture retains released joints.")
        print("Review complete live path and clearance; keep people clear; disconnect reachable.")
        print("Verify rated/protected DC branches and monitor branch current.")
        print("Native goals can keep moving if USB or host fails: tested physical power cutoff required.")
        if args.speed>3:
            print("Faster native profile, not hardware-validated: review swept path and current headroom.")
        if args.mode in ("whole","coordinated"):
            print("Multiple active servos per branch: confirm current limiting and measured")
            print("peak-current headroom below the weakest actual component rating.")
        if not yes("Supported setup, power protection and full path verified; start"):
            print("Cancelled; no motion commands sent.")
            return 1
        fresh = positions(pre.snapshot(reference=initial))
        steps = make_steps(fresh)
        validate_steps(fresh,steps,limits,fw,args.speed)
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("x",encoding="utf-8") as out:
            def log(event):
                out.write(json.dumps({"utc":datetime.now(timezone.utc).isoformat(),**event},
                                     allow_nan=False)+"\n")
                out.flush()
            m = Motion(d,limits,fw,args.speed,log)
            m.transients = pre.transients
            m.temp_history = {sid:list(h) for sid,h in pre.temp_history.items()}
            m.temp_anomaly_ids = set(pre.temp_anomaly_ids)
            log({"event":"prearm","source_hashes":hashes,"initial":fresh,
                 "mode":args.mode,"speed_profile":args.speed,"supported_only":True,
                 "operator_confirmed_protected_supported_setup":True,**meta})
            try:
                run_steps(m,fresh,steps)
                target = steps[-1][1] if steps else fresh
                final = positions(m.snapshot(reference=target))
                errors = [abs(a-b) for a,b in zip(final,target)]
                log({"event":"final_result","target":target,"actual":final,"errors":errors,
                     "within_tolerance":max(errors)<=TOL,"all_torque_off":True,
                     "communication_errors":m.transients,"recoveries":m.restarts,
                     "temperature_anomalies":sorted(m.temp_anomaly_ids),
                     "loaded_validation":False})
                print("PASS: supported sequence completed; maximum error",max(errors),"counts.")
                print(f"Communication errors: {m.transients}; safe group recoveries: {m.restarts}; "
                      f"isolated temperature anomalies: {len(m.temp_anomaly_ids)}")
                return 0
            except BaseException as exc:
                log({"event":"aborted","reason":str(exc) or "Interrupted"})
                raise
            finally:
                original = sys.exc_info()[1]
                try:
                    m.release_all()
                except Exception as cleanup:
                    if original:
                        raise RuntimeError(f"{original}; cleanup: {cleanup}") from cleanup
                    raise
                finally:
                    print("Telemetry:",path)
                    print("Keep mechanical support in place.")
    finally:
        d.close()
