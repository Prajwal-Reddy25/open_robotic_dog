#!/usr/bin/env python3
"""Read-only SO-101-style acquisition for 12 OpenRoboticDog joints.

Requires the existing commission.py and guided_calibration.py.
No servo register writes, torque changes, motion commands or EEPROM changes.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import select
import statistics
import sys
import time
from pathlib import Path
from datetime import datetime, timezone

import commission as c
import guided_calibration as g

HERE = Path(__file__).resolve().parent
IDS = tuple(c.MAPPING)
MARGIN = 40
HOLD = 3
MIN_SWEEP_SAMPLES = 30
REF_SAMPLES = 10
REF_SPREAD_LIMIT = 4

def reference_stats(values):
    if len(values) != REF_SAMPLES or not all(c.count_valid(v) for v in values):
        raise ValueError("Invalid reference capture")
    spread = max(values)-min(values)
    return {
        "reference_count": int(round(statistics.median(values))),
        "reference_spread": spread,
        "reference_stable": spread <= REF_SPREAD_LIMIT,
        "reference_raw": list(values),
    }

def range_summary(reference, sweep, margin=MARGIN):
    # No automatic modulo wrap or invented signed model angle.
    if not isinstance(margin,int) or isinstance(margin,bool) or margin<1:
        raise ValueError("Margin must be a positive integer")
    r = reference_stats(reference)
    if not sweep or not all(c.count_valid(v) for v in sweep):
        raise ValueError("Invalid sweep samples")
    order = sorted(sweep)
    observed_min, observed_max = order[0], order[-1]
    suspicious_wrap = (
        max(observed_max,max(reference))-min(observed_min,min(reference)) >= 2048
        or any(abs(b-a)>=2048 for a,b in zip(sweep,sweep[1:]))
    )
    reasons = []
    if not r["reference_stable"]:
        reasons.append("Standing reference moved during capture")
    if len(sweep)<MIN_SWEEP_SAMPLES:
        reasons.append("Too few sweep samples")
    if suspicious_wrap:
        reasons.append("Possible encoder wrap or range >=180 deg; do not use linear count limits")
    # Require support from at least HOLD samples on each side so one isolated
    # extremum does not become a proposed limit. Keep raw minimum and maximum.
    lo=hi=None
    if len(order)>=2*HOLD:
        lo,hi=order[HOLD-1]+margin,order[-HOLD]-margin
        if not (0<=lo<hi<=4095):
            reasons.append("Insufficient sampled range after margins")
        elif not (lo < min(reference) <= max(reference) < hi):
            reasons.append("Standing reference is not strictly inside shrunken range")
    else:
        reasons.append("Too few samples for inner range")
    accepted=not reasons
    return {
        **r, "samples":len(sweep), "observed_min_count":observed_min,
        "observed_max_count":observed_max, "observed_span_count":observed_max-observed_min,
        "observed_span_deg":(observed_max-observed_min)*360/4096,
        "margin_count":margin, "endpoint_sample_support":HOLD,
        "potential_wrap":suspicious_wrap,
        "candidate_min_count":lo if accepted else None,
        "candidate_max_count":hi if accepted else None,
        "acquisition_status":"CANDIDATE" if accepted else "REVIEW",
        "review_reasons":reasons,
        "direction":None, "reference_deg":None,
        "physical_validation":"NOT_RUN",
    }

def read_frame(d):
    positions=[]
    for sid in IDS:
        position, torque, mode = d.read(sid)
        if torque!=0 or mode!=0:
            raise RuntimeError(f"ID {sid}: torque={torque}, mode={mode}; stop handling and secure robot")
        if not c.count_valid(position):
            raise RuntimeError(f"ID {sid}: invalid encoder count")
        positions.append(position)
    return positions

def columns(rows):
    if not rows or any(len(row)!=len(IDS) for row in rows):
        raise ValueError("Missing or incomplete 12-joint frames")
    return {str(sid):[row[i] for row in rows] for i,sid in enumerate(IDS)}

def build_summary(ref_rows,sweep_rows,margin=MARGIN):
    refs, sweeps = columns(ref_rows), columns(sweep_rows)
    items={}
    for sid in IDS:
        r=range_summary(refs[str(sid)],sweeps[str(sid)],margin)
        r.update(name=c.MAPPING[sid],bus="A" if sid<=6 else "B")
        items[str(sid)]=r
    count=sum(x["acquisition_status"]=="CANDIDATE" for x in items.values())
    return {
        "schema_version":1,
        "type":"raw_count_calibration_candidate_not_active_controller_config",
        "reference":"operator-taught single supported standing pose",
        "acquisition_candidates":count,
        "physical_validation":"NOT_RUN",
        "model_angle_calibration":"PENDING",
        "joints":items,
    }

def format_live(start, now, rows, ref_rows, margin):
    cols=columns(rows)
    refs=columns(ref_rows)
    lines=[f"Elapsed {now-start:6.1f}s  |  Frames {len(rows):5d}  |  Press ENTER to finish",
           " ID Joint        Current   Min   Max   Span   Ref  Status"]
    for i,sid in enumerate(IDS):
        v=cols[str(sid)]
        status=range_summary(refs[str(sid)],v,margin)["acquisition_status"]
        lines.append(f"{sid:3d} {c.MAPPING[sid]:11s} {v[-1]:7d} {min(v):5d} {max(v):5d} "
                     f"{max(v)-min(v):6d} {int(round(statistics.median(refs[str(sid)]))):5d}  {status}")
    return "\n".join(lines)

def write_json(path,d):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(d,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    tmp.replace(path)

def create_run(root):
    root.mkdir(parents=True,exist_ok=True)
    name=datetime.now(timezone.utc).strftime("quickcal_%Y%m%dT%H%M%S_%fZ")
    p=root/name
    p.mkdir()
    return p

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--a",default="/dev/ttyACM0")
    p.add_argument("--b",default="/dev/ttyACM1")
    p.add_argument("--baud",type=int,default=1000000)
    p.add_argument("--margin",type=int,default=MARGIN)
    p.add_argument("--max-seconds",type=float,default=600.0)
    p.add_argument("--output-root",type=Path,default=HERE/"logs")
    args=p.parse_args()
    if args.margin<1 or not math.isfinite(args.max_seconds) or not 10<=args.max_seconds<=1800:
        p.error("Use positive margin and max-seconds between 10 and 1800")
    if not sys.stdin.isatty():
        p.error("Run from an interactive Linux terminal")
    d=g.Dual(args.a,args.b,args.baud)
    run=None
    ref_rows=[]
    sweep_rows=[]
    completed=False
    try:
        models=d.verify(IDS)
        # Read-only. If not torque-off, use the separate release procedure
        # only with all links/body mechanically supported.
        read_frame(d)
        print("All 12 IDs responding in position mode with torque disabled.")
        print("VERIFY: body and all moving links supported, safe supply, disconnect reachable.")
        print("No movement or torque-enable commands are sent. Never force gears or press hard stops.")
        answer=input("Type READY after checking the support and safe electrical conditions: ")
        if answer.strip()!="READY":
            print("Cancelled.")
            return 1
        run=create_run(args.output_root)
        meta={
            "state":"INCOMPLETE","utc":c.utc_now(),"a":args.a,"b":args.b,"baud":args.baud,
            "model_numbers":models,"margin":args.margin,
            "note":"acquisition only; power/support/physical safety not established by code",
        }
        write_json(run/"session.json",meta)
        print("Place robot in ONE reproducible unloaded normal standing geometry. "
              "Support the joints; do not press against a stop.")
        input("Allow it to settle; press ENTER to capture all 12 standing references: ")
        read_frame(d)
        fields=["elapsed_s"]+[f"id_{sid}" for sid in IDS]
        with (run/"reference.csv").open("x",encoding="utf-8",newline="") as f:
            w=csv.writer(f);w.writerow(fields)
            start=time.monotonic()
            for _ in range(REF_SAMPLES):
                frame=read_frame(d)
                ref_rows.append(frame)
                w.writerow([f"{time.monotonic()-start:.6f}",*frame]);f.flush()
                time.sleep(0.06)
        ref=columns(ref_rows)
        unstable=[sid for sid in IDS if not reference_stats(ref[str(sid)])["reference_stable"]]
        for sid in IDS:
            print(f"ID {sid}: {reference_stats(ref[str(sid)])['reference_count']}")
        if unstable:
            print("Reference was not stationary for IDs",unstable,"; secure pose and retry.")
            print("Partial evidence:",run)
            return 1
        print("\nOne continuous manual sweep:")
        print("Move each joint slowly through the usable INTERIOR of its travel, one at a time.")
        print("Hold each safe endpoint for about a second; let other axes remain supported.")
        print("Do not force a hard stop, move a resisting geared motor, or infer multi-axis safety.")
        print("Repeat an endpoint if useful. Press ENTER only when every joint has been explored.")
        input("Press ENTER to begin recording: ")
        start=time.monotonic(); display_at=start
        with (run/"sweep.csv").open("x",encoding="utf-8",newline="") as f:
            w=csv.writer(f);w.writerow(fields)
            while time.monotonic()-start<args.max_seconds:
                frame=read_frame(d)
                sweep_rows.append(frame)
                now=time.monotonic()
                w.writerow([f"{now-start:.6f}",*frame]);f.flush()
                if now>=display_at:
                    print("\033[2J\033[H"+format_live(start,now,sweep_rows,ref_rows,args.margin),flush=True)
                    display_at=now+0.4
                # A line is available only when operator presses Enter.
                ready,_,_=select.select([sys.stdin],[],[],0.05)
                if ready:
                    line=sys.stdin.readline()
                    if line=="":
                        raise RuntimeError("Terminal input closed")
                    if line.strip()=="":
                        completed=True
                        break
        if not completed:
            print("Session time limit expired, no finalized candidate. Partial evidence:",run)
            return 1
        if not sweep_rows:
            raise RuntimeError("No sweep samples")
        summary=build_summary(ref_rows,sweep_rows,args.margin)
        summary.update(acquisition_utc=c.utc_now(),ports={"A":args.a,"B":args.b},
                       data_files={"reference":"reference.csv","sweep":"sweep.csv"})
        write_json(run/"range_report.json",summary)
        meta["state"]="ACQUISITION_COMPLETE"
        meta["candidate_count"]=summary["acquisition_candidates"]
        write_json(run/"session.json",meta)
        print("\nAcquisition ended. No physical safety or model-angle calibration claim.")
        print(f"Candidate ranges: {summary['acquisition_candidates']}/12")
        for sid,r in summary["joints"].items():
            print(f"ID {sid}: ref={r['reference_count']} observed={r['observed_min_count']}.."
                  f"{r['observed_max_count']} candidate={r['candidate_min_count']}.."
                  f"{r['candidate_max_count']} {r['acquisition_status']}")
            if r["review_reasons"]:
                print("   "+"; ".join(r["review_reasons"]))
        print("Evidence directory:",run)
        return 0 if summary["acquisition_candidates"]==12 else 2
    finally:
        d.close()
        if run and not completed: print("Incomplete evidence retained:",run,file=sys.stderr)

if __name__=="__main__":
    try: raise SystemExit(main())
    except KeyboardInterrupt:
        print("Interrupted. Keep support; verify torque state and disconnect if necessary.",file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print("ERROR:",exc,file=sys.stderr)
        raise SystemExit(1)
