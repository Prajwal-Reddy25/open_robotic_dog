import sys
import csv
import json
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import analyze_wrap as a

def sample(ref,steps):
    return [(ref+v)%4096 for v in steps]
def slow_sweep(pos=700,neg=-700):
    return list(range(0,neg,-20))+[neg]*5+list(range(neg,pos,20))+[pos]*5+list(range(pos,0,-20))

class WrapTests(unittest.TestCase):
    def test_increase_wrap(self):
        self.assertEqual(a.delta(4090,20),26)
    def test_decrease_wrap(self):
        self.assertEqual(a.delta(20,4090),-26)
    def test_normal(self):
        r,u=a.analyze_joint([2048]*10,sample(2048,slow_sweep()))
        self.assertEqual(r["unwrapped_span_count"],1400)
        self.assertEqual(r["wrap_crossings_increasing"],0)
        self.assertEqual(r["diagnostic_status"],"RECONSTRUCTED_FOR_REVIEW")
    def test_wrapped(self):
        r,u=a.analyze_joint([3700]*10,sample(3700,slow_sweep()))
        self.assertEqual(r["unwrapped_span_count"],1400)
        self.assertGreater(r["wrap_crossings_increasing"],0)
        self.assertGreater(r["wrap_crossings_decreasing"],0)
        self.assertEqual(r["diagnostic_status"],"RECONSTRUCTED_FOR_REVIEW")
        e=r["reduced_no_seam_envelope"]
        self.assertLessEqual(e["raw_max_count"],4095-40)
        self.assertLess(e["raw_min_count"],3700)
    def test_low_reference_wrap(self):
        r,u=a.analyze_joint([300]*10,sample(300,slow_sweep()))
        self.assertEqual(min(u),-700)
        self.assertGreaterEqual(r["reduced_no_seam_envelope"]["raw_min_count"],40)
    def test_large_true_span(self):
        r,_=a.analyze_joint([3000]*10,sample(3000,slow_sweep(900,-1400)))
        self.assertEqual(r["unwrapped_span_count"],2300)
        self.assertLess(r["reduced_no_seam_envelope"]["raw_max_count"]-
                        r["reduced_no_seam_envelope"]["raw_min_count"],2048)
    def test_anchor(self):
        r,_=a.analyze_joint([2000]*10,sample(2000,[200]+slow_sweep()))
        self.assertEqual(r["diagnostic_status"],"REVIEW")
    def test_jump(self):
        r,_=a.analyze_joint([2000]*10,sample(2000,slow_sweep()+[1000]))
        self.assertEqual(r["diagnostic_status"],"REVIEW")
    def test_gap(self):
        r,_=a.analyze_joint([2000]*10,sample(2000,slow_sweep()),max_gap=0.8)
        self.assertEqual(r["diagnostic_status"],"REVIEW")
    def test_near_seam_no_window(self):
        r,_=a.analyze_joint([10]*10,sample(10,slow_sweep()))
        self.assertIsNone(r["reduced_no_seam_envelope"])
    def test_half_turn(self):
        self.assertEqual(a.delta(0,2048),-2048)
        r,_=a.analyze_joint([2000]*10,[2000]*30+[4048])
        self.assertEqual(r["diagnostic_status"],"REVIEW")

    def test_run_files_and_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            ref=[3700]*12
            steps=slow_sweep()
            rows=[[p]*12 for p in sample(3700,steps)]
            for name,data in (("reference.csv",[ref]*10),("sweep.csv",rows)):
                with (d/name).open("w",newline="") as f:
                    w=csv.writer(f); w.writerow(a.FIELDS)
                    for i,row in enumerate(data): w.writerow([i*0.07,*row])
            report={"schema_version":1,"type":"raw_count_calibration_candidate_not_active_controller_config",
                    "acquisition_utc":"TEST","joints":{}}
            for i in a.IDS:
                vals=[row[i-1] for row in rows]
                report["joints"][str(i)]={"samples":len(vals),"observed_min_count":min(vals),
                    "observed_max_count":max(vals),"reference_raw":[3700]*10,"reference_count":3700,
                    "margin_count":40,"name":f"test{i}","acquisition_status":"REVIEW"}
            (d/"range_report.json").write_text(json.dumps(report))
            (d/"session.json").write_text(json.dumps({"state":"ACQUISITION_COMPLETE"}))
            result,t,traces=a.analyze_run(d,40)
            self.assertEqual(len(result["joints"]),12)
            self.assertEqual(result["joints"]["1"]["unwrapped_span_count"],1400)
            report["joints"]["1"]["samples"]+=1
            (d/"range_report.json").write_text(json.dumps(report))
            with self.assertRaises(ValueError): a.analyze_run(d,40)

if __name__=="__main__":unittest.main()
