import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pose_controller as p

class TestMotion(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name)
        self.wrap=self.root/"wrap.json"
        self.report=self.root/"pose.json"
        self.sit=self.root/"sit.json"
        self.wrap.write_text(json.dumps({
            "schema_version":1,"type":"offline_wrap_analysis_not_active_controller_config",
            "joints":{str(i):{"joint":p.c.MAPPING[i],"reference_count":2000,
                  "diagnostic_status":"RECONSTRUCTED_FOR_REVIEW","review_reasons":[],
                  "reduced_no_seam_envelope":{"raw_min_count":1200,"raw_max_count":2800,
                      "relative_min_count":-800,"relative_max_count":800}} for i in p.IDS}}))
        self.limits, self.wd=p.teach.load_envelopes(self.wrap)
        def snap(v):
            frames=[[v]*12 for _ in range(10)]
            return {"frames":frames,"summary":p.teach.summarize(frames,self.limits)}
        self.snap=snap
        self.r={"schema_version":1,"type":"teach_pose_evidence_not_controller_config",
                "state":"CAPTURE_COMPLETE","wrap_analysis_sha256":self.wd,"limits":self.limits,
                "model_numbers":{str(i):777 for i in p.IDS},
                "poses":{"stand":snap(2000),"crouch":snap(2200),"stand_return":snap(2010)}}
        self.r["evaluation"]=p.teach.evaluate(self.r["poses"])
        self.report.write_text(json.dumps(self.r))
    def data(self):
        return p.load_data(self.wrap,self.report,self.sit)
    def test_exact_endpoints_and_bounds(self):
        poses,limits,_,_=self.data()
        rows=p.plan(poses["stand"],poses["crouch"],limits)
        self.assertEqual(len(rows),101)
        self.assertEqual(rows[0],(0,[2000]*12))
        self.assertEqual(rows[-1],(5,[2200]*12))
        self.assertTrue(all(2000<=v<=2200 for _,a in rows for v in a))
        self.assertTrue(all(a[1][0]<=b[1][0] for a,b in zip(rows,rows[1:])))
    def test_reverse(self):
        poses,l,_,_=self.data()
        rows=p.plan(poses["crouch"],poses["stand"],l)
        self.assertEqual(rows[-1][1],[2000]*12)
    def test_invalid_target(self):
        with self.assertRaises(ValueError): p.plan([2000]*12,[2800]*12,self.limits)
    def test_bad_duration(self):
        with self.assertRaises(ValueError): p.plan([2000]*12,[2050]*12,self.limits,float("nan"))
    def test_missing_sit(self):
        poses,*_=self.data()
        with self.assertRaises(ValueError): p.choose(poses,"sit")
    def test_valid_sit(self):
        poses,l,m,h=self.data()
        self.sit.write_text(json.dumps({"schema_version":1,"type":"supported_sit_candidate",
            "wrap_sha256":h["wrap_sha256"],"pose_report_sha256":h["pose_report_sha256"],
            "model_numbers":m,"pose":self.snap(2300)}))
        self.assertEqual(self.data()[0]["sit"],[2300]*12)
    def test_bad_source_hash(self):
        self.r["wrap_analysis_sha256"]="wrong"
        self.report.write_text(json.dumps(self.r))
        with self.assertRaises(ValueError):self.data()
    def test_tampered_snapshot(self):
        self.r["poses"]["stand"]["summary"]["1"]["median_count"]=2001
        self.report.write_text(json.dumps(self.r))
        with self.assertRaises(ValueError):self.data()
    def test_incomplete_report(self):
        self.r["state"]="INCOMPLETE"
        self.report.write_text(json.dumps(self.r))
        with self.assertRaises(ValueError):self.data()
    def test_disallow_overwrite(self):
        path=self.root/"trajectory.csv"
        rows=p.plan([2000]*12,[2010]*12,self.limits)
        p.write_plan(path,rows)
        with self.assertRaises(FileExistsError):p.write_plan(path,rows)
    def test_gate_pending(self):
        _,_,_,h=self.data()
        ident=p.identity(h,"stand","crouch",30.0)
        f=self.root/"release.json"
        f.write_text(json.dumps({"type":"supported_motion_release","identity":ident,
            "reviewed_by":"","evidence":{k:{"verified":False,"record":""} for k in p.REQUIRED_EVIDENCE}}))
        with self.assertRaises(ValueError):p.validate_release(f,ident)
    def test_gate_mismatched_transition(self):
        _,_,_,h=self.data()
        ident=p.identity(h,"stand","crouch",30.0)
        f=self.root/"release.json"
        f.write_text(json.dumps({"type":"supported_motion_release","identity":ident}))
        with self.assertRaises(ValueError):p.validate_release(f,p.identity(h,"crouch","stand",30.0))
    def test_gate_missing_evidence(self):
        _,_,_,h=self.data()
        ident=p.identity(h,"stand","crouch",30.0)
        f=self.root/"release.json"
        data={"type":"supported_motion_release","identity":ident,"reviewed_by":"test reviewer",
              "evidence":{k:{"verified":True,"record":"missing.txt"} for k in p.REQUIRED_EVIDENCE}}
        f.write_text(json.dumps(data))
        with self.assertRaises(ValueError):p.validate_release(f,ident)
        (self.root/"missing.txt").write_text("simulated unit-test evidence")
        p.validate_release(f,ident)
    def feedback(self):
        return {"id":1,"mode_raw":0,"torque_raw":1,"status_raw":0,
                "position_count":2000,"voltage_raw":122,"temperature_raw":32,
                "load_raw":1024+44,"current_raw":32768+1}
    def test_signed_current_and_load(self):
        p.check_feedback(self.feedback(),self.limits,1,2000)
        f=self.feedback(); f["current_raw"]=32768+100
        with self.assertRaises(RuntimeError):p.check_feedback(f,self.limits,1)
    def test_high_voltage_fault_and_tracking(self):
        for key,v in (("voltage_raw",127),("status_raw",1),("position_count",2041),
                      ("temperature_raw",45),("load_raw",1224)):
            f=self.feedback(); f[key]=v
            with self.assertRaises(RuntimeError):p.check_feedback(f,self.limits,1,2000)
    def test_stop_all_continues_after_error(self):
        class Fake:
            def __init__(self): self.calls=[]
            def bus(self,sid): return self
            def torque(self,sid,enabled):
                self.calls.append((sid,enabled))
                if sid==2: raise RuntimeError("simulated")
        f=Fake()
        self.assertFalse(p.stop_all(f,[1,2,3]))
        self.assertEqual(f.calls,[(3,False),(2,False),(1,False)])

if __name__=="__main__":unittest.main()
