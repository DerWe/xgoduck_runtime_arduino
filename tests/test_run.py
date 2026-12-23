"""Run mode: the running policy drives while the stick points forward, Walk does the rest."""
import unittest
from unittest.mock import patch

import test_headstand as base
import controller
from gamepad import GamepadControl

UPRIGHT, FALLEN = [0., 0., -1.], [0., 1., 0.]


class RunTest(unittest.TestCase):
    feedback = base.HeadstandTest.feedback
    make_motion = base.HeadstandTest.make_motion
    battery_tick = base.HeadstandTest.battery_tick

    def setUp(self):
        base.HeadstandTest.setUp(self)
        unlocked = patch.object(controller, 'LOCKED_TRICKS', ())  # The mechanism stays tested while locked.
        unlocked.start()
        self.addCleanup(unlocked.stop)

    run_for = base.HeadstandTest.run_for

    def drive(self, twist, seconds, gravity=UPRIGHT):
        for _ in range(round(seconds / .1)):
            self.c.command(twist, source='web')
            self.run_for(.1, gravity)

    def model(self):
        return self.c.status()['active_model']

    def test_locked_run_mode_stays_off(self):
        with patch.object(controller, 'LOCKED_TRICKS', ('run',)):
            with self.assertRaisesRegex(ValueError, 'locked'):
                self.access.web_run(True)
            self.assertFalse(self.access.web_run(False)['enabled'])
        self.assertFalse(self.c.run_mode)

    def test_off_by_default_and_only_forward_runs(self):
        self.drive([.2, 0., 0.], .5)
        self.assertEqual(self.model(), 'xgoduck_walk.onnx')
        self.assertTrue(self.access.web_run(True)['enabled'])
        for twist in ([0., 0., 0.], [-.1, 0., 0.], [0., 0., .5]):
            self.drive(twist, .3)
            self.assertEqual(self.model(), 'xgoduck_walk.onnx')
        self.drive([.2, 0., 0.], .3)
        self.assertEqual(self.model(), 'xgoduck_run.onnx')
        self.assertEqual(self.c.twist[0], .2)  # The stick keeps its normal range.

    def test_ramps_up_and_brakes_before_walk_takes_over(self):
        self.access.web_run(True)
        policy = self.c.run_policy
        with patch.object(policy, 'infer', wraps=policy.infer) as infer:
            self.drive([.2, 0., .3], 2.)
            self.drive([0., 0., 0.], 2.5)
            speeds = [call.args[4][0] for call in infer.call_args_list]
            turns = [call.args[4][2] for call in infer.call_args_list]
        step = controller.RUN_ACCEL * controller.CONTROL_PERIOD + 1e-9
        self.assertAlmostEqual(max(speeds), controller.RUN_VMAX)
        self.assertLessEqual(max(abs(b - a) for a, b in zip(speeds, speeds[1:])), step)
        self.assertIn(.3, turns)
        self.assertGreaterEqual(speeds.count(0.) * controller.CONTROL_PERIOD, controller.RUN_SETTLE_S - .05)
        self.assertEqual(self.model(), 'xgoduck_walk.onnx')
        self.assertFalse(self.c.status()['run']['active'])

    def test_gyro_carries_the_tilt_estimate_only_while_running(self):
        imu = lambda: self.c.filter._imu.gravity_tau_s  # noqa: E731
        normal = self.c.filter.gravity_tau_s
        self.access.web_run(True)
        self.drive([0., 0., 0.], .5)
        self.assertEqual(imu(), normal)
        self.drive([.2, 0., 0.], .5)
        self.assertEqual(imu(), controller.RUN_GRAVITY_TAU)
        self.drive([0., 0., 0.], 2.5)
        self.assertEqual(imu(), normal)

    def test_half_stick_and_obstacle_limit(self):
        self.access.web_run(True)
        self.drive([.1, 0., 0.], 1.5)
        self.assertAlmostEqual(self.c.status()['run']['speed'], (controller.RUN_VMIN + controller.RUN_VMAX) / 2)
        with patch.object(self.c, '_run_limit', return_value=0.):
            self.drive([.1, 0., 0.], 2.)
        self.assertFalse(self.c.status()['run']['active'])

    def test_continues_from_the_last_target_of_the_other_gait(self):
        self.access.web_run(True)
        self.drive([0., 0., 0.], .5)
        walk, run = self.c.walk_policy, self.c.run_policy
        walk._act_filt[:] = .1
        with patch.object(run, 'infer', side_effect=lambda *a, **k: run._act_filt.copy()):
            before = walk.action_to_deg(walk._act_filt)
            with patch.object(walk, 'infer', side_effect=lambda *a, **k: walk._act_filt.copy()):
                self.c.command([.2, 0., 0.], source='web')
                self.run_for(.02, UPRIGHT)
        self.assertEqual(self.model(), 'xgoduck_run.onnx')
        for a, b in zip(self.c.last_action[:14], before[:14]):
            self.assertAlmostEqual(a, b, places=3)

    def test_targets_fade_from_run_to_walk(self):
        self.access.web_run(True)
        run, walk = self.c.run_policy, self.c.walk_policy
        with patch.object(run, 'infer', side_effect=lambda *a, **k: run._act_filt * 0 + .8), \
                patch.object(walk, 'infer', side_effect=lambda *a, **k: walk._act_filt * 0):
            self.drive([.2, 0., 0.], 1.)
            self.c.command([0., 0., 0.], source='web')
            knees, blending = [], 0
            for _ in range(150):
                self.c.command([0., 0., 0.], source='web')
                self.run_for(.02, UPRIGHT)
                knees.append(self.c.last_action[3])
                if self.c._run_blend_from:
                    blending += 1
                    with self.assertRaises(ValueError):
                        self.c.set_headstand('up')
        self.assertEqual(self.model(), 'xgoduck_walk.onnx')
        self.assertAlmostEqual(blending * controller.CONTROL_PERIOD, controller.RUN_BLEND_S, delta=.05)
        self.assertGreater(abs(knees[0] - knees[-1]), 20.)
        self.assertLess(max(abs(b - a) for a, b in zip(knees, knees[1:])), 3.)
        self.assertIsNone(self.c._run_blend_from)

    def test_fall_and_torque_off_end_the_run(self):
        self.access.web_run(True)
        self.drive([.2, 0., 0.], 1.)
        self.drive([.2, 0., 0.], .4, FALLEN)
        self.assertEqual(self.c.recovery.phase, 'getup')
        self.assertFalse(self.c.status()['run']['active'])
        self.assertEqual(self.c._run_vx, 0.)

    def test_other_actions_wait_and_skating_excludes_running(self):
        self.access.web_run(True)
        self.drive([.2, 0., 0.], .5)
        for call in (self.c.start_pick, self.c.start_roulade, lambda: self.c.set_sitstand('sit'),
                     lambda: self.c.start_kick('left'), lambda: self.c.set_headstand('up'),
                     lambda: self.c.set_oneleg('up')):
            with self.assertRaises(ValueError):
                call()
        self.drive([0., 0., 0.], 2.5)
        self.access.web_roller(True)
        self.assertFalse(self.c.run_mode)
        with self.assertRaises(ValueError):
            self.access.web_run(True)

    def test_gamepad_toggles(self):
        pad = GamepadControl.__new__(GamepadControl)
        pad.controller = self.c
        self.assertEqual(pad._run_binding('run'), 'run')
        self.assertTrue(self.c.run_mode)
        pad._run_binding('run')
        self.assertFalse(self.c.run_mode)


if __name__ == '__main__':
    unittest.main()
