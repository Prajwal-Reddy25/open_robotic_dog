import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import commission as c

def sample(sid=1, positive=2105):
    return c.calibration_from_measurements(sid, 2048, 0, positive, 1600, 2500, 25)

class FakeBus:
    def __init__(self, fail=False):
        self.p = 2048
        self.enabled = False
        self.steps = []
        self.fail = fail
        self.target = self.p
    def feedback(self, sid):
        return {"position_count": self.p, "mode_raw": 0, "torque_raw": int(self.enabled),
                "temperature_raw": 25, "voltage_raw": 115, "current_raw": 20,
                "moving_raw": 0, "status_raw": 0}
    def read(self, sid, addr, width=1):
        return self.target if addr == 42 else int(self.enabled)
    def goal(self,sid,p):
        self.steps.append(("goal",p))
        if self.enabled and self.fail:
            raise RuntimeError("injected command error")
        self.target=p
        if self.enabled:
            self.p=p
    def torque(self,sid, enabled):
        self.steps.append(("torque",enabled))
        self.enabled=enabled

class Tests(unittest.TestCase):
    def test_roundtrip(self):
        for positive in (2105, 1991):
            x = sample(positive=positive)
            for p in (1625, 1800, 2048, 2100, 2475):
                self.assertEqual(p, c.deg_to_count(x,c.count_to_deg(x,p)))
    def test_mirror(self):
        self.assertEqual(c.jog_target(sample(),2048,2),2071)
        self.assertEqual(c.jog_target(sample(positive=1991),2048,2),2025)
    def test_joint_limits(self):
        with self.assertRaises(ValueError): c.deg_to_count(sample(),100)
        with self.assertRaises(ValueError): c.jog_target(sample(),2475,2)
    def test_jog_size(self):
        for d in (0,6,-6,float("nan"),float("inf")):
            with self.assertRaises(ValueError): c.jog_target(sample(),2048,d)
    def test_wrap_reject(self):
        with self.assertRaises(ValueError):
            c.calibration_from_measurements(1,4090,0,20,10,4095,25)
    def test_config_persist(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"config.json"
            data=c.new_config()
            data["joints"]["1"]=sample()
            c.save_config(data,p)
            self.assertEqual(c.load_config(p),data)
    def test_missing_calibration(self):
        with self.assertRaises(ValueError): c.validate_calibration(c.new_config()["joints"]["1"])
    def test_jog_sequence(self):
        b=FakeBus()
        c.run_jog(b,1,sample(),2,50,100,100,confirm=lambda *a:None)
        self.assertEqual(b.steps,[("goal",2048),("torque",True),("goal",2071),("torque",False)])
        self.assertFalse(b.enabled)
    def test_goal_auto_enable(self):
        class AutoBus(FakeBus):
            def goal(self, sid, p):
                self.enabled = True
                super().goal(sid, p)
        b = AutoBus()
        c.run_jog(b,1,sample(),-1,50,100,100,confirm=lambda *a:None)
        self.assertEqual(b.steps,[("goal",2048),("goal",2037),("torque",False)])
        self.assertFalse(b.enabled)

    def test_seed_readback_mismatch_stops(self):
        class BadSeed(FakeBus):
            def read(self, sid, addr, width=1):
                return self.target + 1 if addr == 42 else super().read(sid,addr,width)
        b = BadSeed()
        with self.assertRaises(RuntimeError):
            c.run_jog(b,1,sample(),-1,50,100,100,confirm=lambda *a:None)
        self.assertEqual(b.steps,[("goal",2048),("torque",False)])

    def test_seed_position_motion_stops(self):
        class BadMotion(FakeBus):
            def goal(self, sid, p):
                super().goal(sid,p)
                self.p = p+4
                self.enabled = True
        b = BadMotion()
        with self.assertRaises(RuntimeError):
            c.run_jog(b,1,sample(),-1,50,100,100,confirm=lambda *a:None)
        self.assertEqual(b.steps,[("goal",2048),("torque",False)])

    def test_jog_fault_cleanup(self):
        b=FakeBus(fail=True)
        with self.assertRaises(RuntimeError):
            c.run_jog(b,1,sample(),2,50,100,100,confirm=lambda *a:None)
        self.assertEqual(b.steps[-1],("torque",False))
        self.assertFalse(b.enabled)
    def test_preflight_fault_no_writes(self):
        b=FakeBus()
        with self.assertRaises(RuntimeError):
            c.run_jog(b,1,sample(),2,20,100,100,confirm=lambda *a:None)
        self.assertEqual(b.steps,[])
    def test_preflight_torque_on_no_writes(self):
        b=FakeBus()
        b.enabled=True
        with self.assertRaises(RuntimeError):
            c.run_jog(b,1,sample(),2,50,100,100,confirm=lambda *a:None)
        self.assertEqual(b.steps,[])

if __name__=="__main__":
    unittest.main()
