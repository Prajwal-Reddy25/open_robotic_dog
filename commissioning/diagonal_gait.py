#!/usr/bin/env python3
"""Supported diagonal-leg joint-space rehearsal using the V4 motion engine.

Offline preview by default. Not a ground-walking or balance controller.
"""
from __future__ import annotations

import argparse
import sys

import pose_controller as pc
import robust_motion as rm
import supported_gait as gait

PAIRS = {
    "fl_rr": ("fl", "rr"),
    "fr_rl": ("fr", "rl"),
}
ORDER = tuple(PAIRS)


def synchronized_steps(initial, stand, crouch, action, pairs, amplitude, cycles):
    """Merge matching single-leg waypoints into one full-vector target per phase.

    The recovery is intentionally sequential; during the gait, each phase
    contains all changed joints of both members of the selected diagonal pair.
    """
    if action not in ("lift", "sagittal"):
        raise ValueError("Choose lift or sagittal; lateral gait is not included")
    if not 1 <= cycles <= 3 or not 1 <= amplitude <= 3:
        raise ValueError("Invalid cycle count or amplitude")
    if not pairs or any(pair not in PAIRS for pair in pairs):
        raise ValueError("Choose a known diagonal pair")
    steps = rm.plan_posture(initial, stand, stand, crouch, "sequential")
    current = list(stand)
    for cycle in range(1, cycles + 1):
        for pair in pairs:
            leg_a, leg_b = PAIRS[pair]
            seq_a = gait.waypoints(action, (leg_a,), stand, crouch, amplitude)
            seq_b = gait.waypoints(action, (leg_b,), stand, crouch, amplitude)
            if len(seq_a) != len(seq_b):
                raise RuntimeError("Diagonal phase count mismatch")
            allowed = set(rm.LEGS[leg_a][1:] + rm.LEGS[leg_b][1:])
            if sum(s <= 6 for s in allowed) != 2 or len(allowed) != 4:
                raise RuntimeError("Unexpected diagonal bus/joint allocation")
            for (_, name_a, pose_a), (_, name_b, pose_b) in zip(seq_a, seq_b):
                if name_a != name_b:
                    raise RuntimeError("Diagonal phase name mismatch")
                goal = list(stand)
                for leg, pose in ((leg_a, pose_a), (leg_b, pose_b)):
                    if any(pose[s-1] != stand[s-1] for s in rm.IDS
                           if s not in rm.LEGS[leg][1:]):
                        raise RuntimeError("Unexpected change outside selected sagittal joints")
                    for sid in rm.LEGS[leg][1:]:
                        goal[sid-1] = pose[sid-1]
                changed = tuple(s for s in rm.IDS if current[s-1] != goal[s-1])
                if not set(changed).issubset(allowed):
                    raise RuntimeError("Unexpected diagonal joint")
                if changed:
                    # CRITICAL: pass ONE group of all changed IDs rather than
                    # looping over individual joints/legs. Motion.group()
                    # arms the group, dispatches all goals, then polls them.
                    label = f"Cycle {cycle} / {leg_a.upper()}+{leg_b.upper()} / {name_a}"
                    steps.append((changed, goal, "gait", label))
                    current = goal
            if current != list(stand):
                raise RuntimeError("Pair did not return to standing geometry")
    return steps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("lift", "sagittal"), nargs="?", default="sagittal")
    parser.add_argument("--pair", choices=(*ORDER, "all"), default="all")
    parser.add_argument("--amplitude", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--cycles", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--speed", type=int, choices=(1, 2, 3, 4, 5, 6), default=3)
    parser.add_argument("--a", default="/dev/ttyACM0")
    parser.add_argument("--b", default="/dev/ttyACM1")
    parser.add_argument("--execute", action="store_true", help="Qualified supported trial only")
    # The V4 launcher uses this value to require multiple-actuator branch review.
    parser.set_defaults(mode="coordinated")
    args = parser.parse_args()
    poses, limits, models, hashes = pc.load_data(pc.DEFAULT_WRAP, pc.DEFAULT_REPORT, None)
    stand, crouch = poses["stand"], poses["crouch"]
    pairs = ORDER if args.pair == "all" else (args.pair,)

    def plan(initial):
        return synchronized_steps(initial, stand, crouch, args.action, pairs,
                                  args.amplitude, args.cycles)

    steps = plan(stand)
    rm.validate_steps(stand, steps, limits, rm.provisional_fw(limits), args.speed)
    print(f"Supported diagonal {args.action}; pairs={','.join(pairs)}; "
          f"amplitude={args.amplitude}; speed={args.speed}; cycles={args.cycles}")
    current = list(stand)
    for group, goal, kind, label in steps:
        if not any(current[s-1] != goal[s-1] for s in group):
            continue
        speeds, nominal = rm.native_plan(current, goal, limits, rm.provisional_fw(limits), args.speed)
        print(f"{label}: IDs {group}, nominal {nominal:.2f} s, profile {speeds}")
        current = list(goal)
    print("Maximum group: four sagittal actuators, two per bus. Recovery may be sequential.")
    print("Joint-space rehearsal only; no Cartesian foot path or dynamic stability validation.")
    if not args.execute:
        print("Offline target and trajectory checks passed; no hardware commands.")
        return 0
    if args.amplitude != 1 or args.speed > 3 or args.cycles != 1:
        parser.error("Experimental powered scope is limited to amplitude 1, speed 1..3 and one cycle")
    # Independent current limiting, peak-current verification and support
    # are external prerequisites; software telemetry cannot establish them.
    print("New four-servo concurrent path: not physically validated.")
    print("Do not proceed without verified branch current limiting and peak-current headroom, "
          "independent body AND link support, a clear path, tested disconnect, and resolved thermal faults.")
    return rm.launch(args, poses, limits, models, hashes, plan,
                     f"diagonal_{args.action}_{args.pair}",
                     {"action": args.action, "pairs": list(pairs),
                      "amplitude": args.amplitude, "cycles": args.cycles,
                      "supported_joint_space_only": True, "diagonal_candidate": True})


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Exception, KeyboardInterrupt) as exc:
        print("STOP:", str(exc) or "Interrupted", file=sys.stderr)
        print("Keep support in place; disconnect power if torque is uncertain.", file=sys.stderr)
        sys.exit(1)
