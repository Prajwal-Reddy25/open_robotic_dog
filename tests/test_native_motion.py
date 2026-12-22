"""Offline/mock verification. Run: python tests/test_native_motion.py
Requires the project's existing commissioning modules; never opens serial ports.
"""
from pathlib import Path
import contextlib
import io
import sys
import unittest
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"commissioning"))
import robust_motion as rm
import supported_gait as gait

STAND=[2086,1147,1890,3636,3276,3109,3214,1400,325,1211,342,3183]
CROUCH=[2087,872,2473,3636,3491,2608,3211,1107,866,1210,626,2599]
TARGET=[(1205,2601),(372,1874),(1288,2717),(3000,4015),(2484,3864),(2263,4003),
        (2661,4015),(695,1972),(80,1222),(360,1889),(80,1170),(2404,4015)]
FIRMWARE=[(892,3264),(639,3359),(814,3191),(0,4095),(0,4095),(0,4095),
          (2010,3664),(924,3143),(0,4095),(0,4095),(0,4095),(0,4095)]
LIMITS={str(s):{"target_min_count":a,"target_max_count":b,
                "review_min_count":a,"review_max_count":b}
        for s,(a,b) in zip(rm.IDS,TARGET)}
FW={s:(max(a,c),min(b,d)) for s,(a,b),(c,d) in zip(rm.IDS,TARGET,FIRMWARE)}

class Clock:
    def __init__(self): self.t=0.
    def monotonic(self): return self.t
    def sleep(self,s): self.t+=s

class Fake:
    def __init__(self,initial, fault=None):
        self.pos=dict(zip(rm.IDS,initial))
        self.goals=dict(self.pos)
        self.velocity={s:80 for s in rm.IDS}
        self.updated={s:rm.time.monotonic() for s in rm.IDS}
        self.heat_reads=0
        self.commands=[]
        self.on=set()
        self.peak=0
        self.branch_peak=[0,0]
        self.fault=fault
        self.writes=0
        self.injected=False
        self.packet=self
        self.closed=False
    def ping(self,sid): return 777
    def close(self): self.closed=True
    def bus(self,sid): return self
    def check(self,comm,err,op):
        if comm or err:
            raise RuntimeError(f"{op}: communication={comm}, servo_error={err}")
    def advance(self,sid):
        now=rm.time.monotonic()
        dt=now-self.updated[sid]
        if sid in self.on and not (self.fault=="stuck" and sid==2 and self.writes>=3):
            delta=self.goals[sid]-self.pos[sid]
            ds=min(abs(delta),self.velocity[sid]*dt)
            self.pos[sid]+=ds if delta>0 else -ds
        self.updated[sid]=now
    def WritePosEx(self,sid,count,speed,acc):
        self.advance(sid)
        self.writes+=1
        self.goals[sid]=count
        self.velocity[sid]=speed
        self.commands.append((sid,count,speed,acc))
        if self.fault=="write" and self.writes==8:
            self.injected=True
            return -7,0
        if self.fault=="persistent" and self.writes>=8:
            return -7,0
        return 0,0
    def read(self,sid,addr,width=1):
        if addr==42:
            if self.fault=="read" and self.writes>=8 and not self.injected:
                self.injected=True
                raise RuntimeError(f"read ID {sid}, addr 42: communication=-7, servo_error=0")
            return self.goals[sid]
        if addr==40: return int(sid in self.on)
        if addr==9: return FIRMWARE[sid-1][0]
        if addr==11: return FIRMWARE[sid-1][1]
        if addr==30: return 1
        raise ValueError(addr)
    def torque(self,sid,on):
        self.advance(sid)
        if on: self.on.add(sid)
        else: self.on.discard(sid)
        self.peak=max(self.peak,len(self.on))
        self.branch_peak=[max(self.branch_peak[0],sum(s<=6 for s in self.on)),
                          max(self.branch_peak[1],sum(s>6 for s in self.on))]
    def feedback(self,sid):
        self.advance(sid)
        hot=self.fault=="thermal" and self.writes>=8 and sid==2
        status=self.fault=="status" and self.writes>=8 and sid==2
        temp=86 if hot else 30
        if self.fault=="gradual_heat" and sid==2:
            temp=44 if self.writes<3 else 47
        if sid==2 and self.writes>=3 and sid in self.on:
            self.heat_reads+=1
            if self.fault=="spike" and self.heat_reads==1:
                temp=47
            if self.fault=="repeat_spike" and self.heat_reads in (1,5):
                temp=47
            if self.fault=="sustained":
                temp=47
            if self.fault=="bad_recheck":
                if self.heat_reads==1: temp=47
                if self.heat_reads==2:
                    raise RuntimeError("read ID 2, addr 63: communication=-7, servo_error=0")
        return dict(id=sid,position_count=round(self.pos[sid]),torque_raw=int(sid in self.on),
                    mode_raw=0,status_raw=int(status),voltage_raw=122,
                    temperature_raw=temp,load_raw=0,current_raw=0,
                    moving_raw=int(sid in self.on and abs(self.pos[sid]-self.goals[sid])>0.5))

class TestMotion(unittest.TestCase):
    def setUp(self):
        self.real_time=rm.time
        rm.time=Clock()
        self.quiet=contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__()
    def tearDown(self):
        self.quiet.__exit__(None,None,None)
        rm.time=self.real_time
    def run_mock(self,initial,steps,speed=3,fault=None):
        rm.validate_steps(initial,steps,LIMITS,FW,speed)
        fake=Fake(initial,fault)
        events=[]
        m=rm.Motion(fake,LIMITS,FW,speed,events.append)
        try:
            rm.run_steps(m,initial,steps)
        finally:
            m.release_all()
        self.assertFalse(fake.on)
        self.assertLessEqual(max(abs(a-b) for a,b in zip(fake.pos.values(),steps[-1][1])),rm.TOL)
        return fake,m,events
    def test_all_plans(self):
        count=0
        for amplitude in (1,2,3):
            for speed in (1,2,3,4,5,6):
                for mode in ("sequential","coordinated"):
                    for action in ("lift","sagittal","lateral","demo"):
                        for legs in [(leg,) for leg in rm.LEGS]+[gait.ORDER]:
                            stages=gait.waypoints(action,legs,STAND,CROUCH,amplitude)
                            rm.validate_steps(STAND,gait.gait_steps(STAND,stages,STAND,CROUCH,mode),
                                              LIMITS,FW,speed)
                            count+=1
        self.assertEqual(count,720)
    def test_posture_from_interrupted(self):
        initial=list(CROUCH)
        initial[1]=1142; initial[7]=1394; initial[2]=2210; initial[8]=630
        for mode,peak in (("sequential",1),("paired",2),("whole",8)):
            f,m,events=self.run_mock(initial,rm.plan_posture(initial,STAND,STAND,CROUCH,mode))
            self.assertLessEqual(f.peak,peak)
            if mode=="paired": self.assertTrue(all(x<=1 for x in f.branch_peak))
            if mode=="whole": self.assertTrue(all(x<=4 for x in f.branch_peak))
    def test_all_demo_modes(self):
        for mode,peak in (("sequential",1),("coordinated",2)):
            stages=gait.waypoints("demo",gait.ORDER,STAND,CROUCH,3)
            f,m,e=self.run_mock(STAND,gait.gait_steps(STAND,stages,STAND,CROUCH,mode))
            self.assertLessEqual(f.peak,peak)
    def test_interrupted_lateral_to_stand(self):
        initial=list(STAND); initial[6]+=115; initial[7]=1312; initial[8]=487
        stages=gait.waypoints("lift",("fl",),STAND,CROUCH,3)
        f,m,e=self.run_mock(initial,gait.gait_steps(initial,stages,STAND,CROUCH,"coordinated"))
        self.assertLessEqual(f.peak,2)
    def test_isolated_corrupt_read(self):
        f,m,e=self.run_mock(CROUCH,rm.plan_posture(CROUCH,STAND,STAND,CROUCH,"paired"),fault="read")
        self.assertTrue(f.injected)
        self.assertEqual(m.transients,1)
        self.assertEqual(m.restarts,0)
    def test_ambiguous_write_replan(self):
        f,m,e=self.run_mock(CROUCH,rm.plan_posture(CROUCH,STAND,STAND,CROUCH,"paired"),fault="write")
        self.assertTrue(f.injected)
        self.assertEqual(m.restarts,1)
        self.assertTrue(any(x["event"]=="group_recovery" for x in e))
    def test_faults_stop_and_release(self):
        for fault in ("thermal","status","persistent","stuck"):
            f=Fake(CROUCH,fault); m=rm.Motion(f,LIMITS,FW,3,lambda r:None)
            try:
                with self.assertRaises(RuntimeError):
                    rm.run_steps(m,CROUCH,rm.plan_posture(CROUCH,STAND,STAND,CROUCH,"paired"))
            finally:
                m.release_all()
            self.assertFalse(f.on)
            if fault!="persistent":
                self.assertEqual(m.restarts,0)
                self.assertLessEqual(f.writes,9)
            else:
                self.assertLessEqual(m.restarts,1)
    def test_outside_corridor_rejected(self):
        p=list(STAND); p[1]=1800
        with self.assertRaises(RuntimeError): rm.check_start(p,STAND,CROUCH)
        p=list(STAND); p[0]+=70; p[3]+=70
        with self.assertRaises(RuntimeError): rm.check_start(p,STAND,CROUCH)
    def test_launch_and_cancel(self):
        args=SimpleNamespace(a="/dev/ttyACM0",b="/dev/ttyACM1",speed=3,mode="paired")
        poses={"stand":STAND,"crouch":CROUCH}
        models={str(s):777 for s in rm.IDS}
        def make_steps(initial):
            return rm.plan_posture(initial,STAND,STAND,CROUCH,"paired")
        with tempfile.TemporaryDirectory() as tmp:
            for answer,expected in (("YES",0),("n",1)):
                f=Fake(CROUCH)
                with patch.object(rm.g,"Dual",return_value=f), patch("builtins.input",return_value=answer), patch.object(rm,"__file__",str(Path(tmp)/"robust_motion.py")):
                    rc=rm.launch(args,poses,LIMITS,models,{},make_steps,"mock",{})
                self.assertEqual(rc,expected)
                self.assertTrue(f.closed)
                self.assertFalse(f.on)
                if expected==1:
                    self.assertEqual(f.writes,0)
                else:
                    self.assertGreater(f.writes,0)
                    self.assertLessEqual(max(abs(a-b) for a,b in zip(f.pos.values(),STAND)),rm.TOL)
            self.assertEqual(len(list((Path(tmp)/"logs").glob("*.jsonl"))),1)
    def test_speed_caps(self):
        for speed in rm.PROFILES:
            speeds,nominal=rm.native_plan(CROUCH,STAND,LIMITS,FW,speed)
            self.assertTrue(all(1<=x<=rm.PROFILES[speed] for x in speeds.values()))
            self.assertGreater(nominal,0)
        self.assertAlmostEqual(rm.native_plan(CROUCH,STAND,LIMITS,FW,6)[1],584/280,delta=0.05)
    def test_native_single_goal_per_segment(self):
        steps=rm.plan_posture(STAND,CROUCH,STAND,CROUCH,"whole")
        f,m,e=self.run_mock(STAND,steps,speed=6)
        self.assertEqual(f.writes,16)  # 8 seeds + 8 travel commands
        self.assertEqual(len([x for x in e if x["event"]=="native_goal"]),8)
        self.assertLessEqual(max(x[2] for x in f.commands),280)
        self.assertTrue(all(x[3]==5 for x in f.commands))
    def test_isolated_temperature_glitch(self):
        steps=rm.plan_posture(CROUCH,STAND,STAND,CROUCH,"paired")
        f,m,e=self.run_mock(CROUCH,steps,fault="spike")
        self.assertEqual(m.temp_anomaly_ids,{2})
        self.assertEqual(len([x for x in e if x["event"]=="temperature_recheck"]),2)
        self.assertEqual(m.restarts,0)
    def test_temperature_guard_sustained_repeated_unreadable(self):
        steps=rm.plan_posture(CROUCH,STAND,STAND,CROUCH,"paired")
        for fault in ("sustained","repeat_spike","bad_recheck","gradual_heat"):
            f=Fake(CROUCH,fault);m=rm.Motion(f,LIMITS,FW,5,lambda r:None)
            try:
                with self.assertRaises(RuntimeError):
                    rm.run_steps(m,CROUCH,steps)
            finally: m.release_all()
            self.assertFalse(f.on)
            self.assertEqual(m.restarts,0)

if __name__=="__main__":
    unittest.main(verbosity=2)
