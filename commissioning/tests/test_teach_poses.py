import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import teach_poses as t

def fixture():
    joints = {}
    for sid, name in t.c.MAPPING.items():
        joints[str(sid)] = {
            "joint": name, "reference_count": 2000, "diagnostic_status": "RECONSTRUCTED_FOR_REVIEW",
            "review_reasons": [],
            "reduced_no_seam_envelope": {"raw_min_count": 1200, "raw_max_count": 2800,
                                         "relative_min_count": -800, "relative_max_count": 800},
        }
    return {"schema_version": 1, "type": "offline_wrap_analysis_not_active_controller_config",
            "joints": joints}

class TeachTests(unittest.TestCase):
    def load(self, report):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/"report.json"
            raw=json.dumps(report).encode()
            p.write_bytes(raw)
            limits,digest=t.load_envelopes(p)
            self.assertEqual(digest, hashlib.sha256(raw).hexdigest())
            return limits

    def test_valid(self):
        lim=self.load(fixture())
        self.assertEqual(lim["1"]["target_min_count"],1240)
        self.assertEqual(lim["12"]["target_max_count"],2760)
    def test_missing_joint(self):
        r=fixture(); del r["joints"]["12"]
        with self.assertRaises(ValueError): self.load(r)
    def test_review(self):
        r=fixture(); r["joints"]["1"]["diagnostic_status"]="REVIEW"
        with self.assertRaises(ValueError): self.load(r)
    def test_mapping(self):
        r=fixture(); r["joints"]["1"]["joint"]="wrong"
        with self.assertRaises(ValueError): self.load(r)
    def test_invalid_span(self):
        r=fixture(); r["joints"]["1"]["reduced_no_seam_envelope"]["raw_max_count"]=3900
        with self.assertRaises(ValueError): self.load(r)
    def test_relative_mismatch(self):
        r=fixture(); r["joints"]["2"]["reduced_no_seam_envelope"]["relative_min_count"]=-7
        with self.assertRaises(ValueError): self.load(r)
    def test_valid_frames(self):
        s=t.summarize([[2000]*12 for _ in range(10)],self.load(fixture()))
        self.assertTrue(all(x["candidate"] for x in s.values()))
    def test_unstable(self):
        frames=[[2000]*12 for _ in range(10)]; frames[0][1]=2005
        s=t.summarize(frames,self.load(fixture()))
        self.assertFalse(s["2"]["candidate"])
    def test_outside_reserve(self):
        s=t.summarize([[1239]*12 for _ in range(10)],self.load(fixture()))
        self.assertFalse(s["1"]["inside_target_interval"])
    def test_invalid_frame(self):
        with self.assertRaises(ValueError):
            t.summarize([[2000]*11 for _ in range(10)],self.load(fixture()))
    def test_return_review(self):
        limits=self.load(fixture())
        a=t.summarize([[2000]*12 for _ in range(10)],limits)
        b=t.summarize([[2020]*12 for _ in range(10)],limits)
        d=t.evaluate({"stand":{"summary":a},"crouch":{"summary":a},"stand_return":{"summary":b}})
        self.assertTrue(d["all_snapshots_candidate"])
        self.assertEqual(d["stand_return_repeatability_status"],"REVIEW")
        self.assertEqual(d["powered_validation"],"NOT_RUN")
    def test_incomplete(self):
        self.assertFalse(t.evaluate({})["all_snapshots_candidate"])

if __name__=="__main__": unittest.main()
