#!/usr/bin/env python3
"""Offline analysis of a quick_calibration run. No serial dependency or writes to servos."""
from __future__ import annotations
import argparse
import csv
import json
import math
import statistics
from pathlib import Path

N = 4096
IDS = tuple(range(1,13))
FIELDS = ["elapsed_s"] + [f"id_{i}" for i in IDS]
MARGIN_DEFAULT = 40
HOLD = 3
STEP_LIMIT = 512  # diagnostic threshold, not a physical limit
ANCHOR_LIMIT = 32
TIME_GAP_LIMIT = 0.5
MIN_SAMPLES = 30

def delta(a,b):
    """Shortest signed increment from previous raw a to next raw b (half-turn ambiguous)."""
    return ((b-a+N//2)%N)-N//2

def load_csv(path):
    t=[]; rows=[]
    with path.open(newline="",encoding="utf-8") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"{path}: unexpected CSV header")
        for line,row in enumerate(reader,2):
            if None in row or any(row.get(k) is None for k in FIELDS):
                raise ValueError(f"{path}:{line}: incomplete/extra fields")
            stamp=float(row["elapsed_s"])
            v=[int(row[f"id_{i}"]) for i in IDS]
            if not math.isfinite(stamp) or stamp<0 or (t and stamp<t[-1]):
                raise ValueError(f"{path}:{line}: invalid timestamp")
            if not all(0<=p<N for p in v):
                raise ValueError(f"{path}:{line}: invalid count")
            t.append(stamp); rows.append(v)
    if not rows: raise ValueError(f"{path}: empty CSV")
    return t,rows

def deg(x):
    return round(x*360/N,6)

def unwrap_series(reference, raw):
    if not raw: raise ValueError("empty sweep")
    if not (0<=reference<N and all(isinstance(p,int) and 0<=p<N for p in raw)):
        raise ValueError("invalid encoder values")
    out=[]; jumps=[]
    previous=reference; u=0
    for p in raw:
        d=delta(previous,p)
        u+=d; out.append(u)
        jumps.append((p-previous,d))
        previous=p
    return out,jumps

def analyze_joint(reference_raw, raw, max_gap=0.0, margin=MARGIN_DEFAULT):
    if len(reference_raw)!=10 or not all(isinstance(x,int) and 0<=x<N for x in reference_raw):
        raise ValueError("Expected 10 valid reference samples")
    if margin<1: raise ValueError("Margin must be positive")
    ref=int(round(statistics.median(reference_raw)))
    unwrapped,jumps=unwrap_series(ref,raw)
    # Anchor reference capture to first sweep frame; step-based unwrapping requires
    # slow manual motion and no unknown turn between samples.
    cross_pos=sum(a<-N//2 and b>0 for a,b in jumps[1:])
    cross_neg=sum(a>N//2 and b<0 for a,b in jumps[1:])
    reasons=[]
    if max(reference_raw)-min(reference_raw)>4: reasons.append("Reference was not stationary")
    if abs(unwrapped[0])>ANCHOR_LIMIT: reasons.append("First sweep frame differs from standing capture by >32 counts; branch anchor uncertain")
    if len(raw)<MIN_SAMPLES: reasons.append("Too few frames")
    if any(abs(d)>STEP_LIMIT for _,d in jumps): reasons.append("Large wrapped step >512 counts; continuity requires inspection")
    if any(abs(d)==N//2 for _,d in jumps): reasons.append("Ambiguous exact half-turn step")
    if max_gap>TIME_GAP_LIMIT: reasons.append("Sampling gap >0.5 s; inspect continuity")
    lo0,hi0=min(unwrapped),max(unwrapped)
    span=hi0-lo0
    if span>=N: reasons.append("At least one full turn reconstructed; not a normal bounded leg joint")
    order=sorted(unwrapped)
    lo=hi=None
    linear=None
    if len(order)>=2*HOLD:
        lo,hi=order[HOLD-1]+margin,order[-HOLD]-margin
        if not lo<0<hi: reasons.append("Reference outside conservative unwrapped interval")
    else: reasons.append("Insufficient endpoint support")
    if not reasons:
        # Restrict to same raw page as standing, inset from digital seam.
        # Also restrict relative interval to +/- 80 degrees so legacy software
        # requiring strictly <180 deg can evaluate it. Review only.
        lim80=math.floor(80*N/360)
        ll=max(lo,-ref+margin,-lim80)
        hh=min(hi,(N-1)-ref-margin,lim80)
        if ll<0<hh:
            linear={"raw_min_count":ref+ll,"raw_max_count":ref+hh,
                    "relative_min_count":ll,"relative_max_count":hh,
                    "relative_min_deg":deg(ll),"relative_max_deg":deg(hh),
                    "note":"Reduced no-seam, <180 degree review envelope; not an active safe limit"}
    return {
        "reference_count":ref, "sample_count":len(raw),
        "raw_min":min(raw),"raw_max":max(raw),
        "raw_span_deg":deg(max(raw)-min(raw)),
        "unwrapped_min_relative_count":lo0,"unwrapped_max_relative_count":hi0,
        "unwrapped_min_relative_deg":deg(lo0),"unwrapped_max_relative_deg":deg(hi0),
        "unwrapped_span_count":span,"unwrapped_span_deg":deg(span),
        "wrap_crossings_increasing":cross_pos,"wrap_crossings_decreasing":cross_neg,
        "largest_wrapped_step_count":max(abs(d) for _,d in jumps),
        "first_sweep_relative_count":unwrapped[0],
        "max_frame_gap_s":round(max_gap,6),
        "diagnostic_status":"REVIEW" if reasons else "RECONSTRUCTED_FOR_REVIEW",
        "review_reasons":reasons,
        "unwrapped_candidate_relative_min_count":lo if not reasons else None,
        "unwrapped_candidate_relative_max_count":hi if not reasons else None,
        "reduced_no_seam_envelope":linear,
        "model_direction":None,"model_reference_deg":None,
        "physical_validation":"NOT_RUN",
    },unwrapped

def analyze_run(run, margin):
    report=json.loads((run/"range_report.json").read_text(encoding="utf-8"))
    session=json.loads((run/"session.json").read_text(encoding="utf-8"))
    if session.get("state")!="ACQUISITION_COMPLETE":
        raise ValueError("Original acquisition incomplete")
    if report.get("schema_version")!=1 or report.get("type")!="raw_count_calibration_candidate_not_active_controller_config":
        raise ValueError("Unexpected original range report")
    _,refs=load_csv(run/"reference.csv")
    stamps,rows=load_csv(run/"sweep.csv")
    gap=max((b-a for a,b in zip(stamps,stamps[1:])),default=0)
    joints={}; traces={}
    for ix,sid in enumerate(IDS):
        key=str(sid);old=report["joints"][key]
        ref=[r[ix] for r in refs]; raw=[r[ix] for r in rows]
        if (len(raw)!=old["samples"] or min(raw)!=old["observed_min_count"] or
            max(raw)!=old["observed_max_count"] or ref!=old["reference_raw"] or
            round(statistics.median(ref))!=old["reference_count"]):
            raise ValueError(f"ID {sid}: original CSV/report mismatch")
        if old.get("margin_count")!=margin:
            raise ValueError("Margin differs from original acquisition; keep original margin")
        result,trace=analyze_joint(ref,raw,gap,margin)
        result["joint"]=old["name"];result["prior_status"]=old["acquisition_status"]
        joints[key]=result;traces[key]=trace
    return {
        "schema_version":1,"type":"offline_wrap_analysis_not_active_controller_config",
        "original_acquisition_utc":report["acquisition_utc"],"source_files":["reference.csv","sweep.csv","range_report.json","session.json"],
        "assumption":"Continuous slow manual rotation: no hidden half-turn or larger between adjacent samples",
        "diagnostic_limits":{"max_step_count":STEP_LIMIT,"anchor_count":ANCHOR_LIMIT,"max_gap_s":TIME_GAP_LIMIT,"margin_count":margin,"no_seam_relative_cap_deg":80},
        "physical_validation":"NOT_RUN","joints":joints,
    }, stamps, traces

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True,help="Existing quickcal timestamp directory")
    args=parser.parse_args()
    run=args.run.resolve()
    out_json=run/"wrap_analysis.json"
    out_csv=run/"unwrapped_sweep.csv"
    if out_json.exists() or out_csv.exists():
        raise SystemExit("Analysis outputs already exist; do not overwrite. Move them aside to rerun.")
    original=json.loads((run/"range_report.json").read_text(encoding="utf-8"))
    margin=original["joints"]["1"]["margin_count"]
    if not isinstance(margin,int) or margin<1: raise ValueError("Invalid original margin")
    result,stamps,traces=analyze_run(run,margin)
    with out_csv.open("x",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(["elapsed_s"]+[f"id_{i}_relative_count" for i in IDS])
        for k,t in enumerate(stamps):w.writerow([t,*[traces[str(i)][k] for i in IDS]])
    with out_json.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False);f.write("\n")
    print(" ID Joint      Raw span    Reconstructed span   Seam crossings   Diagnostic")
    for sid,r in result["joints"].items():
        print(f"{sid:>3} {r['joint']:10} {r['raw_span_deg']:8.2f}° {r['unwrapped_span_deg']:12.2f}° "
              f"{r['wrap_crossings_increasing']+r['wrap_crossings_decreasing']:10}   {r['diagnostic_status']}")
        e=r["reduced_no_seam_envelope"]
        if e: print(f"    Reduced raw-count review envelope: {e['raw_min_count']}..{e['raw_max_count']}")
        for reason in r["review_reasons"]:print("   !",reason)
    print("Saved:",out_json,out_csv)
    print("Offline analysis only. No configuration activated and no hardware command sent.")

if __name__=="__main__":
    main()
