"""Offline/mock tests for paired leg planning and V4 controller concurrency."""
import contextlib
import io
import unittest

from test_native_motion import Clock, Fake, STAND, CROUCH, LIMITS, FW
import robust_motion as rm
import diagonal_gait as dg


class DiagonalTests(unittest.TestCase):
    def setUp(self):
        self.real_time = rm.time
        rm.time = Clock()
        self.quiet = contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__()

    def tearDown(self):
        self.quiet.__exit__(None, None, None)
        rm.time = self.real_time

    def plan(self, action="sagittal", pairs=dg.ORDER, amplitude=1, cycles=1, initial=STAND):
        return dg.synchronized_steps(initial, STAND, CROUCH, action, pairs, amplitude, cycles)

    def test_exact_four_joint_groups(self):
        steps = self.plan("lift")
        active = [g for g, _, k, _ in steps if k == "gait"]
        self.assertEqual(active, [(2, 3, 11, 12)] * 2 + [(5, 6, 8, 9)] * 2)
        self.assertEqual(steps[-1][1], STAND)

    def test_all_preview_profiles(self):
        count = 0
        for action in ("lift", "sagittal"):
            for pairs in (("fl_rr",), ("fr_rl",), dg.ORDER):
                for amp in (1, 2, 3):
                    for cycles in (1, 2, 3):
                        steps = self.plan(action, pairs, amp, cycles)
                        for speed in range(1, 7):
                            rm.validate_steps(STAND, steps, LIMITS, FW, speed)
                            count += 1
                        self.assertEqual(steps[-1][1], STAND)
        self.assertEqual(count, 324)

    def test_mock_four_servos_energized(self):
        fake = Fake(STAND)
        events = []
        engine = rm.Motion(fake, LIMITS, FW, 3, events.append)
        steps = self.plan("sagittal")
        try:
            rm.run_steps(engine, STAND, steps)
        finally:
            engine.release_all()
        self.assertEqual(fake.peak, 4)
        self.assertEqual(fake.branch_peak, [2, 2])
        self.assertFalse(fake.on)
        self.assertTrue(all(abs(fake.pos[s] - STAND[s-1]) <= rm.TOL for s in rm.IDS))
        starts = [tuple(e["ids"]) for e in events if e["event"] == "group_start"]
        self.assertIn((2, 3, 11, 12), starts)
        self.assertIn((5, 6, 8, 9), starts)

    def test_interrupted_recovery(self):
        initial = list(STAND)
        for sid in (2, 3, 11, 12):
            initial[sid-1] = round(STAND[sid-1] + .3 * (CROUCH[sid-1] - STAND[sid-1]))
        steps = self.plan("lift", initial=initial)
        rm.validate_steps(initial, steps, LIMITS, FW, 3)
        fake = Fake(initial)
        engine = rm.Motion(fake, LIMITS, FW, 3, lambda e: None)
        try:
            rm.run_steps(engine, initial, steps)
        finally:
            engine.release_all()
        self.assertEqual(fake.peak, 4)
        self.assertFalse(fake.on)

    def test_thermal_fault_stops_and_releases(self):
        fake = Fake(STAND, "thermal")
        engine = rm.Motion(fake, LIMITS, FW, 3, lambda e: None)
        with self.assertRaises(RuntimeError):
            try:
                rm.run_steps(engine, STAND, self.plan("lift"))
            finally:
                engine.release_all()
        self.assertFalse(fake.on)

    def test_no_lateral_or_haa_motion(self):
        for group, _, kind, _ in self.plan():
            if kind == "gait":
                self.assertTrue(set(group).isdisjoint(rm.HAA))
        with self.assertRaises(ValueError):
            self.plan("lateral")


if __name__ == "__main__":
    unittest.main(verbosity=2)
