"""Offline-only evidence reproduction. No imports from the motion controller."""
import argparse
import csv
import gzip
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence/derived"
PLOTS = ROOT / "evidence/plots"
REP = {
    "sequential_crouch": "sequential_crouch_20261221T223300_977020Z",
    "sequential_stand": "sequential_stand_20261221T223353_848235Z",
    "paired_crouch": "sync_paired_crouch_20261221T230544_556163Z",
    "lift_fl": "gait_lift_fl_20261221T234115_237085Z",
    "sagittal_all": "gait_sagittal_all_20261221T234233_461342Z",
    "lateral_all": "gait_lateral_all_20261221T234602_640263Z",
    "demo_all": "gait_demo_all_20261221T234926_682193Z",
    "v3_paired_crouch": "sync_v3_paired_crouch_20261222T002351_954037Z",
    "v3_paired_stand": "sync_v3_paired_stand_20261222T002437_829935Z",
    "v3_whole_crouch": "sync_v3_whole_crouch_20261222T002535_553887Z",
    "v3_whole_stand": "sync_v3_whole_stand_20261222T002549_497855Z",
    "v4_whole_crouch_near": "sync_v4_whole_crouch_20261222T004829_780955Z",
    "v4_whole_stand": "sync_v4_whole_stand_20261222T004834_357727Z",
    "v4_demo_abort": "gait_v4_demo_all_20261222T004923_860772Z",
}
def seconds(a,b):
    return (datetime.fromisoformat(b["utc"])-datetime.fromisoformat(a["utc"])).total_seconds()

def write_csv(name, rows):
    if not rows: return
    with (OUT/name).open("w", newline="") as f:
        w=csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

def main(no_plots=False):
    OUT.mkdir(exist_ok=True,parents=True); PLOTS.mkdir(exist_ok=True,parents=True)
    records={}; summaries=[]; faults=[]
    manifest=list(csv.DictReader((ROOT/"evidence/telemetry_manifest.csv").open()))
    for m in manifest:
        raw=gzip.decompress((ROOT/m["release_path"]).read_bytes())
        assert len(raw)==int(m["uncompressed_bytes"]) and hashlib.sha256(raw).hexdigest()==m["sha256_uncompressed"]
        rows=[json.loads(line) for line in raw.splitlines() if line.strip()]
        run=Path(m["original_archive_path"]).stem
        records[run]=rows
        first=next((r for r in rows if r.get("event")=="prearm"),rows[0])
        last=next((r for r in reversed(rows) if r.get("event") in ("final_result","aborted")),rows[-1])
        outcomes=Counter(r.get("event") for r in rows)
        result="aborted" if outcomes["aborted"] else "completed" if (last.get("within_tolerance") is True or (last.get("event")=="final_result" and "within_tolerance" not in last and isinstance(last.get("max_error"),int) and last["max_error"]<=16 and last.get("all_torque_off") is True)) else "other"
        family=("V4 posture" if run.startswith("sync_v4") else "V4 gait" if run.startswith("gait_v4") else "Diagonal" if run.startswith("diagonal_") else "Earlier")
        goals=outcomes["native_goal"]+outcomes["setpoints"]+outcomes["travel_command"]
        feedback=[r for r in rows if r.get("event")=="feedback"]
        errors=last.get("errors",[])
        max_error=max(errors) if errors and isinstance(errors,list) else last.get("max_error","")
        summary=dict(run=run,family=family,result=result,mode=first.get("mode",""),speed=first.get("speed_profile",""),duration_s=round(seconds(first,last),3),max_error_counts=max_error,command_events=goals,phase_completions=outcomes["phase_complete"],group_completions=outcomes["group_complete"],reported_torque_off=last.get("all_torque_off",""),torque_off_verified_event=bool(outcomes["torque_off_verified"]),min_voltage_raw=min((r["voltage_raw"] for r in feedback if "voltage_raw" in r),default=""),max_temp_raw=max((r["temperature_raw"] for r in feedback if "temperature_raw" in r),default=""),communication_errors=last.get("communication_errors",""),recoveries=last.get("recoveries",""),reason=last.get("reason",""))
        summaries.append(summary)
        if result=="aborted" and "temperature" in summary["reason"].lower():
            match=re.search(r"ID (\d+)",summary["reason"]); sid=int(match.group(1)) if match else None
            fs=[r for r in feedback if r.get("id")==sid and "temperature_raw" in r]
            a,b=(fs[-2],fs[-1]) if len(fs)>1 else ({},{})
            faults.append(dict(run=run,id=sid,previous_temp=a.get("temperature_raw",""),last_temp=b.get("temperature_raw",""),dt_s=round(seconds(a,b),6) if a and b else "",last_voltage_raw=b.get("voltage_raw",""),last_current_raw=b.get("current_raw",""),reason=summary["reason"]))
    write_csv("run_summary.csv",summaries); write_csv("temperature_faults.csv",faults)
    by_run={s["run"]:s for s in summaries}
    write_csv("representative_trials.csv",[dict(label=k,**by_run[v]) for k,v in REP.items()])
    pose=json.loads((ROOT/"commissioning/logs/teachposes_20261221T042751_863861Z/pose_report.json").read_text())
    wrap_path=ROOT/pose["source_wrap_analysis"]
    assert hashlib.sha256(wrap_path.read_bytes()).hexdigest()==pose["wrap_analysis_sha256"]
    wrap=json.loads(wrap_path.read_text())
    fw=[(892,3264),(639,3359),(814,3191),(0,4095),(0,4095),(0,4095),(2010,3664),(924,3143),(0,4095),(0,4095),(0,4095),(0,4095)]
    cal=[]
    for i,(lo,hi) in enumerate(fw,1):
        j=str(i); lim=pose["limits"][j]; w=wrap["joints"][j]
        a=pose["poses"]["stand"]["summary"][j]["median_count"]; b=pose["poses"]["crouch"]["summary"][j]["median_count"]
        cal.append(dict(id=i,joint=lim["joint"],raw_span_deg=w["raw_span_deg"],unwrapped_span_deg=w["unwrapped_span_deg"],seam_crossings=w["wrap_crossings_increasing"]+w["wrap_crossings_decreasing"],raw_target_min=lim["target_min_count"],raw_target_max=lim["target_max_count"],firmware_min_reported=lo,firmware_max_reported=hi,intersection_min=max(lo,lim["target_min_count"]),intersection_max=min(hi,lim["target_max_count"]),stand=a,crouch=b))
    write_csv("calibration_joint_summary.csv",cal)
    counts=Counter((s["family"],s["result"]) for s in summaries)
    print("Verified raw log hashes:",len(manifest))
    print("Outcomes:",dict(counts))
    print("V4 completed without recorded native goal:",[s["run"] for s in summaries if s["family"].startswith("V4") and s["result"]=="completed" and not s["command_events"]])
    for label,run in REP.items():
        s=by_run[run];print(label,s["result"],s["max_error_counts"],s["duration_s"],s["command_events"])
    if no_plots: return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi":125,"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"axes.grid":True,"grid.alpha":.18})
    def save(fig,name):
        fig.tight_layout(); fig.savefig(PLOTS/(name+".png"),dpi=180,bbox_inches="tight"); plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4))
    ids=list(range(1,13)); ax.bar([i-.18 for i in ids],[r["raw_span_deg"] for r in cal],.36,label="Raw span",color="#91a5b6")
    ax.bar([i+.18 for i in ids],[r["unwrapped_span_deg"] for r in cal],.36,label="Reconstructed",color="#267a85")
    ax.set(xticks=ids,xlabel="Servo ID",ylabel="Sweep span (degrees)",title="Encoder seam reconstruction (offline review only)");ax.legend();save(fig,"encoder_wrap")
    labels=["v3_whole_stand","v4_whole_stand"]
    fig,axs=plt.subplots(2,2,figsize=(10,6),sharex=True)
    for sid,ax in zip([2,3,8,9],axs.flat):
        for label,color in zip(labels,["#8995a5","#167d83"]):
            rows=records[REP[label]]; first=rows[0]; fb=[r for r in rows if r.get("event")=="feedback" and r.get("id")==sid]
            ax.plot([seconds(first,r) for r in fb],[r["position_count"] for r in fb],label=label.replace("_whole_stand"," measured"),color=color,lw=1.5)
            if label.startswith("v3"):
                sp=[r for r in rows if r.get("event")=="setpoints"]
                ax.plot([seconds(first,r) for r in sp],[r["counts"][sid-1] for r in sp],ls=":",color=color,label="V3 streamed setpoints")
            else:
                g=next(r for r in rows if r.get("event")=="native_goal" and r["id"]==sid)
                ax.scatter(seconds(first,g),g["target"],marker="x",c=color,s=45,label="V4 issued endpoint")
        ax.set_title(f"ID {sid} — {cal[sid-1]['joint']}");ax.set_ylabel("Encoder count");ax.set_xlabel("Seconds from prearm")
    axs[0,0].legend(fontsize=8);fig.suptitle("Representative crouch → stand: streamed V3 vs native V4");save(fig,"stand_motion")
    fig,ax=plt.subplots(figsize=(8,4))
    for label,shift,color in zip(labels,[-.17,.17],["#8995a5","#167d83"]):
        r=next(r for r in records[REP[label]] if r.get("event")=="final_result")
        ax.bar([i+shift for i in ids],r["errors"],.34,label=label[:2].upper(),color=color)
    ax.axhline(16,color="#b86c32",ls="--",label="Provisional tolerance (16)")
    ax.set(xticks=ids,xlabel="Servo ID",ylabel="Absolute endpoint error (counts)",title="Representative standing endpoints, torque released");ax.legend();save(fig,"stand_error")
    rows=records[REP["v4_demo_abort"]];fb=[r for r in rows if r.get("event")=="feedback" and r.get("id")==5]; fb=fb[-25:];t0=fb[0]
    fig,ax=plt.subplots(figsize=(8,4));ts=[seconds(t0,r) for r in fb]
    ax.plot(ts,[r["temperature_raw"] for r in fb],marker="o",ms=3,color="#bd5347");ax.axhline(45,ls="--",color="#6f7880",label="Software threshold 45")
    ax.set(xlabel="Seconds from first of last 25 ID 5 samples",ylabel="Reported temperature (raw)",title="V4 demo interruption: ID 5 telemetry");ax.legend();save(fig,"temperature_event")
    fig,ax=plt.subplots(figsize=(8,4));families=["Earlier","V4 posture","V4 gait","Diagonal"];bottom=[0]*len(families)
    for status,color in [("completed","#277f80"),("aborted","#c97058"),("other","#a6acb5")]:
        values=[counts[(f,status)] for f in families];ax.bar(families,values,bottom=bottom,label=status,color=color)
        for i,v in enumerate(values):
            if v:ax.text(i,bottom[i]+v/2,str(v),ha="center",va="center",color="white",weight="bold")
        bottom=[a+b for a,b in zip(bottom,values)]
    ax.set(ylabel="Archived run logs",title="Program-recorded outcomes (not a controlled reliability test)");ax.legend();save(fig,"run_outcomes")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--no-plots",action="store_true");main(p.parse_args().no_plots)
