#!/usr/bin/env python3
"""V4 supported native leg motions with larger candidate amplitudes and live recovery.

These are raw-joint-space rehearsals, not validated foot trajectories or
load-bearing walking. New larger motions require physical clearance review.
"""
from __future__ import annotations

import argparse
import sys

import pose_controller as pc
import robust_motion as rm

ORDER=("fl","rr","fr","rl")


def waypoints(action,legs,stand,crouch,amplitude):
    if amplitude not in (1,2,3):
        raise ValueError("Amplitude must be 1, 2 or 3")
    out=[]
    flex=0.30*amplitude
    lateral=40*amplitude
    for leg in legs:
        haa,hfe,kfe=rm.LEGS[leg]
        def pose(hfe_fraction=flex,haa_offset=0):
            p=list(stand)
            for sid,fraction in ((hfe,hfe_fraction),(kfe,flex)):
                i=sid-1
                p[i]=round(stand[i]+fraction*(crouch[i]-stand[i]))
            p[haa-1]+=haa_offset
            return p
        def add(name,p):
            out.append((leg,name,p))
        add("flex",pose())
        if action in ("sagittal","demo"):
            # Never extrapolate sagittal positions beyond the taught corridor.
            add("sagittal_A",pose(max(0.0,0.30-0.25*amplitude)))
            add("sagittal_B",pose(min(1.0,0.30+0.25*amplitude)))
            add("flex_center",pose())
        if action in ("lateral","demo"):
            add("lateral_plus_count",pose(haa_offset=lateral))
            add("lateral_minus_count",pose(haa_offset=-lateral))
            add("flex_center",pose())
        add("return_stand",list(stand))
    return out


def gait_steps(initial,stages,stand,crouch,mode):
    # First restore supported stand from any allowed interrupted posture/gait.
    # Sequential mode never energizes >1; coordinated mode uses paired
    # separate-bus recovery before energizing at most two same-leg joints.
    recovery_mode="sequential" if mode=="sequential" else "paired"
    steps=rm.plan_posture(initial,stand,stand,crouch,recovery_mode)
    current=list(stand)
    for leg,name,goal in stages:
        changed=tuple(s for s in rm.IDS if current[s-1]!=goal[s-1])
        if not set(changed).issubset(rm.LEGS[leg]):
            raise RuntimeError("Unexpected change outside selected leg")
        if len(changed)>2:
            raise RuntimeError("Unexpected group size")
        active_groups=[changed] if mode=="coordinated" else [(s,) for s in changed]
        for group in active_groups:
            for sid in group:
                current[sid-1]=goal[sid-1]
            steps.append((group,list(current),"gait",f"{leg.upper()} / {name}"))
    return steps


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("lift","sagittal","lateral","demo"))
    p.add_argument("--leg",choices=(*rm.LEGS,"all"),default="fl")
    p.add_argument("--amplitude",choices=(1,2,3),type=int,default=3,
                   help="1=earlier tested targets; 3=larger candidate flex/lateral targets")
    rm.add_options(p,"sequential",("sequential","coordinated"))
    args=p.parse_args()
    poses,limits,models,hashes=pc.load_data(pc.DEFAULT_WRAP,pc.DEFAULT_REPORT,None)
    stand,crouch=poses["stand"],poses["crouch"]
    legs=ORDER if args.leg=="all" else (args.leg,)
    stages=waypoints(args.action,legs,stand,crouch,args.amplitude)
    def make_steps(initial):
        return gait_steps(initial,stages,stand,crouch,args.mode)
    planned=make_steps(stand)
    rm.validate_steps(stand,planned,limits,rm.provisional_fw(limits),args.speed)
    print(f"Supported {args.action}; legs={','.join(legs)}; mode={args.mode}; "
          f"amplitude={args.amplitude}; speed={args.speed}")
    if args.amplitude>1:
        print("NEW candidate amplitudes: review mechanical clearance for the entire path.")
    print("Physical foot lift/direction not established; raw encoder-space targets.")
    for leg,name,target in stages:
        print(f"{leg.upper():2} {name:20} "+" ".join(f"{s}:{target[s-1]}" for s in rm.LEGS[leg]))
    if not args.execute:
        print("Offline target and trajectory checks passed; no hardware commands.")
        return 0
    return rm.launch(args,poses,limits,models,hashes,make_steps,
                     f"gait_v4_{args.action}_{args.leg}",
                     {"action":args.action,"legs":list(legs),"amplitude":args.amplitude,
                      "supported_joint_space_only":True})


if __name__=="__main__":
    try:
        sys.exit(main())
    except (Exception,KeyboardInterrupt) as exc:
        print("STOP:",str(exc) or "Interrupted",file=sys.stderr)
        print("Keep support in place; disconnect power if torque is uncertain.",file=sys.stderr)
        sys.exit(1)
