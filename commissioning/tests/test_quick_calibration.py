import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import quick_calibration as q

def sweep(a=1400,b=2600):
    return [a]*5+list(range(a,b,20))+[b]*5

class Fake:
    def __init__(self,bad=None):self.bad=bad
    def read(self,sid):return 2000,1 if sid==self.bad else 0,0

class TestQuick(unittest.TestCase):
    def test_normal(self):
        r=q.range_summary([2000]*10,sweep())
        self.assertEqual((r["candidate_min_count"],r["candidate_max_count"]),(1440,2560))
        self.assertEqual(r["acquisition_status"],"CANDIDATE")
        self.assertIsNone(r["direction"])
    def test_unstable_ref(self):
        r=q.range_summary([2000]*9+[2010],sweep())
        self.assertEqual(r["acquisition_status"],"REVIEW")
    def test_wrap(self):
        r=q.range_summary([4000]*10,[3900]*20+[30]*20)
        self.assertTrue(r["potential_wrap"])
        self.assertIsNone(r["candidate_min_count"])
    def test_small_travel(self):
        r=q.range_summary([2000]*10,[1990]*30+[2010]*30)
        self.assertEqual(r["acquisition_status"],"REVIEW")
    def test_one_sided_travel(self):
        r=q.range_summary([2000]*10,sweep(2000,2600))
        self.assertEqual(r["acquisition_status"],"REVIEW")
    def test_single_outlier(self):
        r=q.range_summary([2000]*10,sweep()+[1000])
        self.assertEqual(r["observed_min_count"],1000)
        self.assertEqual(r["candidate_min_count"],1440)
    def test_not_enough_frames(self):
        r=q.range_summary([2000]*10,[1400,2000,2600])
        self.assertEqual(r["acquisition_status"],"REVIEW")
    def test_no_enabled_torque(self):
        self.assertEqual(q.read_frame(Fake()),[2000]*12)
        with self.assertRaises(RuntimeError):q.read_frame(Fake(9))
    def test_invalid_count(self):
        with self.assertRaises(ValueError):q.range_summary([2000]*10,sweep()+[-1])
    def test_12_outputs(self):
        r=q.build_summary([[2000]*12]*10,[[v]*12 for v in sweep()])
        self.assertEqual(r["acquisition_candidates"],12)
        self.assertEqual(r["physical_validation"],"NOT_RUN")
    def test_incomplete_frame(self):
        with self.assertRaises(ValueError):q.columns([[2000]*11])
    def test_large_margin(self):
        r=q.range_summary([2000]*10,sweep(),900)
        self.assertEqual(r["acquisition_status"],"REVIEW")

if __name__=="__main__":unittest.main()
