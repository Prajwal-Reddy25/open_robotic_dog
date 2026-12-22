#!/usr/bin/env python3
"""OpenRoboticDog guided calibration. No goal, enable-torque or EEPROM writes.

Requires commissioning/commission.py from M4.1. The ONLY hardware write
in this tool is the explicitly confirmed 'release' (torque disable).
"""
from __future__ import annotations
import argparse
import json
import math
import statistics
import sys
import time
from pathlib import Path
from contextlib import contextmanager
import commission as c

HERE = Path(__file__).resolve().parent
ALL = list(c.MAPPING)
DEFAULT_SESSION = HERE / "calibration_evidence.json"
DEFAULT_ANGLES = HERE / "reference_angles.json"
SAMPLES = 10
REPEATS = 3
STATIONARY_LIMIT = 4
REPEAT_LIMIT = 8
MARGIN = 40

def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    tmp.replace(path)

def load_session(path):
    if not Path(path).exists():
        return {"schema": 1, "events": [], "references": {}, "ranges": {}}
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("schema") != 1:
        raise ValueError("Unrecognized session schema")
    return d

def record(path, session, event):
    event["utc"] = c.utc_now()
    session["events"].append(event)
    save(path, session)

def tick_summary(values):
    if not values or not all(c.count_valid(v) for v in values):
        raise ValueError("Invalid encoder data")
    spread = max(values)-min(values)
    if spread >= 2048:
        raise ValueError("Possible 0/4095 wrap or excessive motion")
    return {"median": int(round(statistics.median(values))), "spread": spread,
            "first": values[0], "last": values[-1]}

def repeat_summary(groups):
    if len(groups) != REPEATS or any(len(g) != SAMPLES for g in groups):
        raise ValueError(f"Need exactly {REPEATS} captures of {SAMPLES} samples")
    ticks = [tick_summary(g) for g in groups]
    medians = [t["median"] for t in ticks]
    summary = tick_summary(medians)
    # Check every raw sample for wrap as well.
    combined = tick_summary([x for g in groups for x in g])
    monotonic = (all(a<b for a,b in zip(medians,medians[1:]))
                 or all(a>b for a,b in zip(medians,medians[1:])))
    return {**summary, "capture_medians": medians, "capture_spreads": [t["spread"] for t in ticks],
            "raw_min": min(x for g in groups for x in g),
            "raw_max": max(x for g in groups for x in g),
            "monotonic": monotonic,
            "pass": summary["spread"] <= REPEAT_LIMIT and all(t["spread"] <= STATIONARY_LIMIT for t in ticks)}

def conservative_range(ref_groups, neg_groups, pos_groups, margin=MARGIN):
    ref, neg, pos = map(repeat_summary, (ref_groups,neg_groups,pos_groups))
    if not all(s["pass"] for s in (ref,neg,pos)):
        raise ValueError("Stationary or repeated-pose variation exceeds provisional threshold")
    med = ref["median"]
    # Physical negative/positive are about the model's actual positive joint axis.
    if neg["raw_max"] < ref["raw_min"] and ref["raw_max"] < pos["raw_min"]:
        direction = 1
        low, high = neg["raw_max"], pos["raw_min"]
    elif pos["raw_max"] < ref["raw_min"] and ref["raw_max"] < neg["raw_min"]:
        direction = -1
        low, high = pos["raw_max"], neg["raw_min"]
    else:
        raise ValueError("Endpoints must bracket reference without overlapping; check direction or wrap")
    full_span = max(ref["raw_max"],neg["raw_max"],pos["raw_max"])-min(ref["raw_min"],neg["raw_min"],pos["raw_min"])
    if full_span >= 2048:
        raise ValueError("Possible wrap or range >=180 degrees: cannot export to existing controller")
    if margin < 1:
        raise ValueError("Margin must be positive")
    lo, hi = low+margin, high-margin
    if not lo < ref["raw_min"] <= med <= ref["raw_max"] < hi:
        raise ValueError("Conservative limits do not contain reference; choose different reference")
    return {"reference_count": med, "direction": direction,
            "safe_min_count": lo, "safe_max_count": hi, "margin_counts": margin,
            "reference_stats": ref, "negative_stats": neg, "positive_stats": pos}

class Dual:
    def __init__(self,a,b,baud):
        if TrackPath(a) == TrackPath(b):
            raise ValueError("A and B refer to the same device")
        self.a = c.Bus(a,baud)
        try:
            self.b = c.Bus(b,baud)
        except BaseException:
            self.a.close()
            raise
    def bus(self,sid):
        return self.a if sid<=6 else self.b
    def close(self):
        try: self.a.close()
        finally: self.b.close()
    def verify(self,ids):
        return {str(sid): self.bus(sid).ping(sid) for sid in ids}
    def read(self,sid):
        b = self.bus(sid)
        return b.pos(sid), b.read(sid,c.TORQUE), b.read(sid,c.MODE)
    def release(self,sid):
        self.bus(sid).torque(sid,False)

def TrackPath(path):
    return Path(path).resolve()

@contextmanager
def connected(args):
    d = Dual(args.a,args.b,args.baud)
    try: yield d
    finally: d.close()

def capture(d, ids, require_off=True):
    counts = {str(sid): [] for sid in ids}
    for _ in range(SAMPLES):
        for sid in ids:
            p,torque,mode = d.read(sid)
            if require_off and torque != 0:
                raise RuntimeError(f"ID {sid}: torque not disabled; stop and support before manual repositioning")
            if mode != 0:
                raise RuntimeError(f"ID {sid}: unexpected mode {mode}; inspect firmware")
            counts[str(sid)].append(p)
        time.sleep(0.06)
    return counts

def check_all_released(d):
    for i in ALL:
        _, torque, mode = d.read(i)
        if torque != 0 or mode != 0:
            raise RuntimeError(f"ID {i} torque/mode={torque}/{mode}; all joints must be released and supported before handling")

def collect(d, ids, instructions, repeat=REPEATS):
    groups = {str(i): [] for i in ids}
    for n in range(repeat):
        check_all_released(d)
        input(f"Capture {n+1}/{repeat}: {instructions}\nSettle, remove hand pressure, keep fixture stable. Press ENTER: ")
        check_all_released(d)
        values = capture(d,ids)
        for sid,v in values.items():
            groups[sid].append(v)
            print(f"ID {sid}: {tick_summary(v)}")
    return groups

def show(groups):
    for sid,v in groups.items():
        try:
            s = repeat_summary(v)
            print(f"ID {sid}: medians={s['capture_medians']}, spread={s['spread']} counts, "
                  f"stationary={s['capture_spreads']}, "
                  f"{'PASS' if s['pass'] else 'REVIEW'}, monotonic={s['monotonic']}")
        except ValueError as exc:
            print(f"ID {sid}: REVIEW {exc}")

def get_range(session,sid):
    key = str(sid)
    ref = session["references"].get(key)
    data = session["ranges"].get(key)
    if ref is None or data is None: raise ValueError("Missing reference or endpoints")
    return conservative_range(ref,data["negative"],data["positive"],data["margin"])

def export_config(session,angles):
    result = c.new_config()
    for sid in ALL:
        key = str(sid)
        r = get_range(session,sid)
        entry = angles.get(key)
        if not isinstance(entry,dict):
            raise ValueError(f"ID {sid}: missing reference angle")
        q = entry.get("angle_deg")
        source = entry.get("source","")
        if not isinstance(q,(int,float)) or isinstance(q,bool) or not math.isfinite(q) or not str(source).strip():
            raise ValueError(f"ID {sid}: measured/model-consistent reference angle and source required")
        item = result["joints"][key]
        item.update({k:r[k] for k in ("reference_count","direction","safe_min_count","safe_max_count")})
        item.update(reference_deg=q,calibrated_utc=c.utc_now())
        c.validate_calibration(item)
    return result

def ids_arg(raw):
    if raw == ["all"]:
        return ALL
    result = [int(x) for x in raw]
    if len(set(result))!=len(result) or not all(x in ALL for x in result):
        raise ValueError("Use distinct IDs 1..12 or all")
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--a",default="/dev/ttyACM0")
    p.add_argument("--b",default="/dev/ttyACM1")
    p.add_argument("--baud",type=int,default=1000000)
    p.add_argument("--session",type=Path,default=DEFAULT_SESSION)
    sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("verify","release","diagnose","reference"):
        z=sub.add_parser(name)
        z.add_argument("--ids",nargs="+",default=["all"])
    z=sub.add_parser("limits")
    z.add_argument("--id",type=c.id_type,required=True)
    z.add_argument("--margin",type=int,default=MARGIN)
    sub.add_parser("report")
    z=sub.add_parser("export")
    z.add_argument("--angles",type=Path,default=DEFAULT_ANGLES)
    z.add_argument("--output",type=Path,default=HERE/"joint_calibration_candidate.json")
    args=p.parse_args()
    session=load_session(args.session)
    if args.cmd=="report":
        n=0
        for sid in ALL:
            try:
                r=get_range(session,sid)
                n+=1
                print(f"{sid:2} {c.MAPPING[sid]}: measured candidate; ref={r['reference_count']}, "
                    f"sign={r['direction']:+}, range={r['safe_min_count']}..{r['safe_max_count']}, "
                    f"repeat spreads={r['reference_stats']['spread']}/{r['negative_stats']['spread']}/{r['positive_stats']['spread']}")
            except ValueError as exc:
                print(f"{sid:2} {c.MAPPING[sid]}: PENDING/REVIEW ({exc})")
        print(f"{n}/12 candidate ranges. This is NOT physical acceptance.")
        return 0
    if args.cmd=="export":
        if args.output.exists() or args.output.resolve()==c.CONFIG.resolve():
            raise ValueError("Choose new candidate path; active calibration is never overwritten")
        angles=json.loads(args.angles.read_text(encoding="utf-8"))
        config=export_config(session,angles)
        save(args.output,config)
        print(f"Candidate saved at {args.output}; inspect and physically verify before installing")
        return 0
    ids=ids_arg(args.ids) if hasattr(args,"ids") else [args.id]
    with connected(args) as d:
        # Keep the actual bus mapping explicit; never guess/swizzle automatically.
        models=d.verify(ids)
        if args.cmd=="verify":
            entries={str(i): {"model":models[str(i)], "position_torque_mode":d.read(i)} for i in ids}
            record(args.session,session,{"type":"verify","a":args.a,"b":args.b,"entries":entries})
            print(json.dumps(entries,indent=2))
        elif args.cmd=="release":
            c.require_confirmation("WARNING: disabling torque can cause sudden collapse. "
            "Body AND every affected link mechanically supported; no hands in sweep; "
            "both power paths verified; physical disconnect available. No power-on movement command is sent.",
            "RELEASE")
            for sid in ids:
                d.release(sid)
                print(f"ID {sid}: torque-off acknowledged")
                record(args.session,session,{"type":"release","id":sid})
            print("Keep robot supported. Do not power-cycle with hands in the mechanism.")
        elif args.cmd=="diagnose":
            print("Use the SAME safe interior fixture pose each time; move away between captures. Never press a hard stop.")
            data=collect(d,ids,"Approach the marked pose gently from the same direction")
            record(args.session,session,{"type":"repeatability","captures":data})
            show(data)
        elif args.cmd=="reference":
            print("Use a supported fixture holding the desired reproducible reference pose. "
                  "You may use normal standing geometry ONLY unloaded; all selected servos must be torque-off.")
            data=collect(d,ids,"Safely move away and re-approach the same reference fixture pose")
            for sid,v in data.items():
                session["references"][sid]=v
                # Changing reference invalidates previous limits, even if they look similar.
                session["ranges"].pop(sid,None)
            record(args.session,session,{"type":"reference","captures":data})
            show(data)
        elif args.cmd=="limits":
            key=str(args.id)
            if args.margin<1: raise ValueError("Margin must be positive")
            ref=session["references"].get(key)
            if ref is None or not repeat_summary(ref)["pass"]:
                raise ValueError("Record a reproducible reference for this joint first")
            neg,pos=[],[]
            for n in range(REPEATS):
                for label,result in (("NEGATIVE",neg),("POSITIVE",pos)):
                    check_all_released(d)
                    input(f"Trial {n+1}/{REPEATS}: place ID {args.id} at a safe interior {label} angle "
                          "relative to reference using URDF axis. Avoid hard stops; release pressure and settle. ENTER: ")
                    check_all_released(d)
                    group=capture(d,ids)[key]
                    print(tick_summary(group))
                    result.append(group)
            session["ranges"][key]={"negative":neg,"positive":pos,"margin":args.margin}
            record(args.session,session,{"type":"range","id":args.id,"captures":session["ranges"][key]})
            show({key+" negative":neg,key+" positive":pos})
            print(json.dumps(get_range(session,args.id),indent=2))
    return 0

if __name__=="__main__":
    try: raise SystemExit(main())
    except KeyboardInterrupt:
        print("Interrupted; support robot, verify torque states; use hardware disconnect if needed.",file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print("ERROR:",exc,file=sys.stderr)
        raise SystemExit(1)
