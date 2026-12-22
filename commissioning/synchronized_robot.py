#!/usr/bin/env python3
"""V4 supported native posture control. Replan from measured interrupted poses.

Offline preview by default. Not for unsupported/load-bearing operation.
"""
from __future__ import annotations

import argparse
import sys
import json
from pathlib import Path

import pose_controller as pc
import robust_motion as rm

# Keep the familiar V2 offline telemetry inspection command.
def log_data(path):
    """Read recorded evidence only; never opens serial ports."""
    prearm, abort = None, None
    latest, stats, complete = {}, {}, set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        kind = r.get("event")
        if kind == "prearm":
            if prearm is not None:
                raise ValueError("Multiple prearm records")
            prearm = r
        elif kind == "feedback":
            sid = r["id"]
            latest[sid] = r
            voltage, temperature = r["voltage_raw"], r["temperature_raw"]
            st = stats.setdefault(sid, [voltage, voltage, temperature])
            st[0] = min(st[0], voltage)
            st[1] = max(st[1], voltage)
            st[2] = max(st[2], temperature)
        elif kind == "group_complete":
            complete.update(r["ids"])
        elif kind == "aborted":
            abort = r
        elif kind == "final_result":
            return {"prearm": prearm, "abort": None, "latest": latest,
                    "stats": stats, "complete": complete}
    return {"prearm": prearm, "abort": abort, "latest": latest,
            "stats": stats, "complete": complete}


def print_log_report(data):
    print("Recorded stop:", data["abort"]["reason"] if data["abort"] else "No abort recorded")
    print("ID Last_count Last_V Last_temp Min_V Max_V Max_temp Observed_guard")
    for sid, f in sorted(data["latest"].items()):
        vmin, vmax, tmax = data["stats"][sid]
        flags = []
        if vmin < 115: flags.append("LOW_VOLTAGE")
        if vmax > 126: flags.append("HIGH_VOLTAGE")
        if tmax >= 45: flags.append("TEMPERATURE")
        print(f"{sid:2} {f['position_count']:10} {f['voltage_raw']/10:6.1f} "
              f"{f['temperature_raw']:9} {vmin/10:5.1f} {vmax/10:5.1f} "
              f"{tmax:8} {','.join(flags) or '-'}")
    print("Completed active IDs:", sorted(data["complete"]))
    print("Log inspection only. No motor commands.")



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pose",choices=("stand","crouch"),nargs="?")
    parser.add_argument("--inspect-log",type=Path)
    parser.add_argument("--resume",type=Path,help="Optional old log for reference; live pose is used")
    rm.add_options(parser,"paired",("sequential","paired","whole"))
    args=parser.parse_args()
    if args.inspect_log is not None:
        if args.execute or args.pose or args.resume:
            parser.error("--inspect-log is offline-only")
        print_log_report(log_data(args.inspect_log))
        return 0
    if not args.pose:
        parser.error("Provide stand or crouch")
    poses,limits,models,hashes=pc.load_data(pc.DEFAULT_WRAP,pc.DEFAULT_REPORT,None)
    stand,crouch=poses["stand"],poses["crouch"]
    target=poses[args.pose]
    source=crouch if args.pose=="stand" else stand
    print(f"Supported target: {args.pose}; mode={args.mode}; speed={args.speed}")
    print("Target:",target)
    print("Fresh live pose automatically used inside the reviewed recovery corridor.")
    if args.resume:
        data=log_data(args.resume)
        print_log_report(data)
        h=data.get("prearm")
        if not h or not data.get("abort") or h.get("target")!=target:
            raise RuntimeError("Resume log is not an interrupted run to this target")
        print("Previous fault must be resolved. Current pose will be rechecked.")
    def make_steps(initial):
        return rm.plan_posture(initial,target,stand,crouch,args.mode)
    planned=make_steps(source)
    rm.validate_steps(source,planned,limits,rm.provisional_fw(limits),args.speed)
    for group,goal,kind,label in planned:
        if any(source[s-1]!=goal[s-1] for s in group):
            a=list(source)
            for s in group:
                a[s-1]=goal[s-1]
            speeds,nominal=rm.native_plan(source,a,limits,rm.provisional_fw(limits),args.speed)
            print(f"Group {group}: ~{nominal:.1f} s + acceleration/settle; speed caps {speeds}")
    if not args.execute:
        print("Offline preview only; no hardware commands.")
        return 0
    return rm.launch(args,poses,limits,models,hashes,make_steps,
                     f"sync_v4_{args.mode}_{args.pose}",
                     {"target_pose":args.pose,"target":target,
                      "source":"live_measured","resumed_from":str(args.resume) if args.resume else None})


if __name__=="__main__":
    try:
        sys.exit(main())
    except (Exception,KeyboardInterrupt) as exc:
        print("STOP:",str(exc) or "Interrupted",file=sys.stderr)
        print("Keep support in place; disconnect power if torque is uncertain.",file=sys.stderr)
        sys.exit(1)
