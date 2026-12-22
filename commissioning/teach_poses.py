#!/usr/bin/env python3
"""Read-only, supported teach-pose feasibility check; no controller config writes."""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

import commission as c
import guided_calibration as g
import quick_calibration as quick

HERE = Path(__file__).resolve().parent
SAMPLES = 10
STATIONARY_LIMIT = 4
REPEAT_LIMIT = 8
# Additional provisional reserve for pose targets, within the already reduced envelope.
RESERVE = 40
IDS = tuple(c.MAPPING)
POSES = ("stand", "crouch", "stand_return")


def load_envelopes(path):
    raw = Path(path).read_bytes()
    report = json.loads(raw)
    if (report.get("schema_version") != 1
            or report.get("type") != "offline_wrap_analysis_not_active_controller_config"
            or set(report.get("joints", {})) != set(map(str, IDS))):
        raise ValueError("Expected complete offline wrap_analysis.json")
    limits = {}
    for sid in IDS:
        j = report["joints"][str(sid)]
        if (j.get("joint") != c.MAPPING[sid]
                or j.get("diagnostic_status") != "RECONSTRUCTED_FOR_REVIEW"
                or j.get("review_reasons") != []):
            raise ValueError(f"ID {sid}: unresolved wrap diagnostic or mapping mismatch")
        e = j.get("reduced_no_seam_envelope")
        if not isinstance(e, dict):
            raise ValueError(f"ID {sid}: missing reduced review envelope")
        ref, lo, hi = j.get("reference_count"), e.get("raw_min_count"), e.get("raw_max_count")
        if not (all(c.count_valid(v) for v in (ref, lo, hi))
                and 0 < lo + RESERVE < ref < hi - RESERVE < 4095
                and hi - lo < 2048):
            raise ValueError(f"ID {sid}: invalid reduced envelope or reference reserve")
        if e.get("relative_min_count") != lo-ref or e.get("relative_max_count") != hi-ref:
            raise ValueError(f"ID {sid}: inconsistent relative bounds")
        limits[str(sid)] = {"joint": c.MAPPING[sid], "reference_count": ref,
                            "review_min_count": lo, "review_max_count": hi,
                            "target_min_count": lo+RESERVE, "target_max_count": hi-RESERVE}
    return limits, hashlib.sha256(raw).hexdigest()


def summarize(frames, limits):
    if (len(frames) != SAMPLES or any(len(f) != len(IDS) for f in frames)
            or not all(c.count_valid(v) for f in frames for v in f)):
        raise ValueError("Expected ten complete raw 12-joint frames")
    out = {}
    for i, sid in enumerate(IDS):
        values = [f[i] for f in frames]
        e = limits[str(sid)]
        med = round(statistics.median(values))
        spread = max(values)-min(values)
        stationary = spread <= STATIONARY_LIMIT
        inside = e["target_min_count"] <= min(values) <= max(values) <= e["target_max_count"]
        out[str(sid)] = {
            "joint": e["joint"], "median_count": med, "spread_count": spread,
            "stationary": stationary, "inside_target_interval": inside,
            "candidate": stationary and inside,
            "delta_from_original_stand_count": med-e["reference_count"],
            "delta_encoder_deg": (med-e["reference_count"]) * 360 / 4096,
            "clearance_to_review_min_count": min(values)-e["review_min_count"],
            "clearance_to_review_max_count": e["review_max_count"]-max(values),
        }
    return out


def evaluate(poses):
    complete = set(poses) == set(POSES)
    all_candidate = complete and all(j["candidate"] for p in poses.values()
                                      for j in p["summary"].values())
    repeat = {}
    if "stand" in poses and "stand_return" in poses:
        for sid in IDS:
            k = str(sid)
            a, b = [poses[n]["summary"][k] for n in ("stand", "stand_return")]
            delta = b["median_count"] - a["median_count"]
            repeat[k] = {"delta_count": delta, "abs_delta_deg": abs(delta)*360/4096,
                         "within_provisional_repeat_threshold": abs(delta) <= REPEAT_LIMIT}
    return {"complete": complete, "all_snapshots_candidate": all_candidate,
            "stand_return_repeatability": repeat,
            "stand_return_repeatability_status":
                ("NOT_RUN" if not repeat else "WITHIN_THRESHOLD" if
                 all(v["within_provisional_repeat_threshold"] for v in repeat.values()) else "REVIEW"),
            "continuous_path_validation": "NOT_RUN",
            "model_angle_calibration": "PENDING",
            "powered_validation": "NOT_RUN",
            "physical_safety": "NOT_ESTABLISHED"}


def capture(args, limits, digest):
    d = g.Dual(args.a, args.b, args.baud)
    try:
        models = d.verify(IDS)
        g.check_all_released(d)
        print("12 joints responding; torque-off and position mode verified.")
        print("Independently support body AND links; use a verified protected supply, reachable physical disconnect.")
        print("Never force hard stops or resistive gears. Stop if anything moves unexpectedly.")
        print("Do not remove support. This tool sends no goal/torque/EEPROM writes.")
        if input("Type READY when these conditions are verified: ").strip() != "READY":
            return 1
        run = quick.create_run(args.output_root)
        # Reuse the unique directory mechanism; clearly distinguish this session.
        new_run = run.with_name(run.name.replace("quickcal_", "teachposes_", 1))
        run.rename(new_run)
        run = new_run
        report = {"schema_version": 1, "type": "teach_pose_evidence_not_controller_config",
                  "utc": c.utc_now(), "wrap_analysis_sha256": digest,
                  "source_wrap_analysis": str(args.wrap), "model_numbers": models,
                  "ports": {"A": args.a, "B": args.b}, "target_reserve_count": RESERVE,
                  "limits": limits, "poses": {}, "state": "INCOMPLETE"}
        report["evaluation"] = evaluate(report["poses"])
        quick.write_json(run/"pose_report.json", report)
        print("Evidence directory:", run)
        prompts = {
            "stand": "Arrange a supported normal standing geometry. No weight on the servos.",
            "crouch": "Arrange a modest supported crouch (not full sitting). Use a fixture, not hand pressure.",
            "stand_return": "Re-approach the same supported standing geometry.",
        }
        for name in POSES:
            g.check_all_released(d)
            print("\n"+prompts[name])
            if input("Let settle; ENTER to record or type STOP to finish: ").strip() != "":
                return 1
            frames = []
            for _ in range(SAMPLES):
                frames.append(quick.read_frame(d))
                time.sleep(0.06)
            summary = summarize(frames, limits)
            report["poses"][name] = {"frames": frames, "summary": summary}
            report["evaluation"] = evaluate(report["poses"])
            quick.write_json(run/"pose_report.json", report)
            print(" ID Joint          Count   Spread  Delta_ref   Result")
            for sid, v in summary.items():
                print(f"{sid:>3} {v['joint']:13} {v['median_count']:5} "
                      f"{v['spread_count']:8} {v['delta_from_original_stand_count']:10}   "
                      f"{'CANDIDATE' if v['candidate'] else 'REVIEW'}")
            if not all(v["candidate"] for v in summary.values()):
                print("Snapshot outside reserved interval or not stationary. Stop; review evidence before continuing.")
                return 1
        report["state"] = "CAPTURE_COMPLETE"
        quick.write_json(run/"pose_report.json", report)
        print("Snapshot candidates:", report["evaluation"]["all_snapshots_candidate"])
        print("Standing return:", report["evaluation"]["stand_return_repeatability_status"])
        print("Saved:", run/"pose_report.json")
        print("No trajectory, collision, stability, power or powered safety validation.")
        return 0
    finally:
        d.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wrap", type=Path, required=True)
    p.add_argument("--a", default="/dev/ttyACM0")
    p.add_argument("--b", default="/dev/ttyACM1")
    p.add_argument("--baud", type=int, default=1000000)
    p.add_argument("--output-root", type=Path, default=HERE/"logs")
    p.add_argument("--check-only", action="store_true", help="Validate source offline without opening ports")
    args = p.parse_args()
    try:
        limits, digest = load_envelopes(args.wrap)
        for sid, e in limits.items():
            print(f"ID {sid:>2} {e['joint']:10} pose review interval {e['target_min_count']}..{e['target_max_count']}")
        if args.check_only:
            print("Offline source check successful; no hardware opened.")
            return 0
        return capture(args, limits, digest)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, EOFError, KeyboardInterrupt) as exc:
        print(f"STOP: {exc}; no active calibration or controller config written.")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
