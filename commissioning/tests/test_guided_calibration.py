import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import guided_calibration as g

def group_at(count):
    return [[count+i%2 for i in range(g.SAMPLES)] for _ in range(g.REPEATS)]

class TestGuided(unittest.TestCase):
    def test_repeat(self):
        stats=g.repeat_summary(group_at(2000))
        self.assertTrue(stats["pass"])
        self.assertEqual(stats["spread"],0)
    def test_drift(self):
        data=[group_at(i)[0] for i in (2000,2006,2012)]
        stats=g.repeat_summary(data)
        self.assertFalse(stats["pass"])
        self.assertTrue(stats["monotonic"])
    def test_noise(self):
        data=group_at(2000)
        data[1][0]=2009
        self.assertFalse(g.repeat_summary(data)["pass"])
    def test_wrap(self):
        data=group_at(4095)
        for row in data: row[0]=0; row[1:]=[4095]*9
        with self.assertRaises(ValueError):g.repeat_summary(data)
    def test_positive(self):
        r=g.conservative_range(group_at(2000),group_at(1600),group_at(2400))
        self.assertEqual(r["direction"],1)
        self.assertEqual((r["safe_min_count"],r["safe_max_count"]),(1641,2360))
    def test_negative(self):
        r=g.conservative_range(group_at(2000),group_at(2400),group_at(1600))
        self.assertEqual(r["direction"],-1)
    def test_ref_outside(self):
        with self.assertRaises(ValueError):g.conservative_range(group_at(1500),group_at(1600),group_at(2400))
    def test_interval_wrap(self):
        with self.assertRaises(ValueError):g.conservative_range(group_at(2000),group_at(200),group_at(3800))
    def test_too_large_margin(self):
        with self.assertRaises(ValueError):g.conservative_range(group_at(2000),group_at(1600),group_at(2400),500)
    def test_export_valid(self):
        d={"references":{str(i):group_at(2000) for i in g.ALL},
           "ranges":{str(i):{"negative":group_at(1600),"positive":group_at(2400),"margin":40} for i in g.ALL}}
        a={str(i):{"angle_deg":0,"source":"TEST ONLY"} for i in g.ALL}
        self.assertEqual(len(g.export_config(d,a)["joints"]),12)
        a["2"]["angle_deg"]=None
        with self.assertRaises(ValueError):g.export_config(d,a)
    def test_ids(self):
        self.assertEqual(g.ids_arg(["all"]),g.ALL)
        with self.assertRaises(ValueError):g.ids_arg(["1","1"])
    def test_capture_requires_torque_off(self):
        class Fake:
            def read(self,sid): return 2000,1,0
        with self.assertRaises(RuntimeError):g.capture(Fake(),[1])

if __name__=="__main__":unittest.main()
