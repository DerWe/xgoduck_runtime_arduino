"""Headstand: standing -> balancing on the head -> standing, without physical I/O."""
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'python'))
sys.path.insert(0, str(ROOT / 'tests'))
import controller
import wire
from gamepad import GamepadControl
import test_motion_baseline as baseline

DRIVER = 'a' * 24
UPRIGHT, INVERTED = [0., 0., -1.], [0., 0., 1.]


class HeadstandTest(unittest.TestCase):
    feedback = baseline.BaselineTest.feedback
    make_motion = baseline.BaselineTest.make_motion
    battery_tick = baseline.BaselineTest.battery_tick

    def setUp(self):
        self.make_motion(enabled=True, synchronized_clock=True)
        self.c.set_mode('policy')
        self.c.step()

    def run_for(self, seconds, gravity, **feedback):
        for _ in range(round(seconds / .02)):
            self.now += .02
            self.feedback(**feedback)
            self.c.filtered['grav'] = list(gravity)
            self.c.filtered['gyro_rad'] = [0.] * 3
            self.c.step()
            self.access.tick()
            if self.c.action_preparation:
                self.c._keep_warm_idle()

    def prepare(self):
        for _ in range(30):
            if self.c.action_preparation is None:
                return
            self.run_for(.02, UPRIGHT)
        self.fail('headstand was not prepared')

    def start(self, **kwargs):
        reply = self.access.web_headstand('up', **kwargs)
        self.assertTrue(reply['preparing'])
        self.prepare()
        self.assertEqual(self.c.headstand_phase, 'up')

    def test_full_cycle_commands_and_returns_to_walk(self):
        policy = self.c.headstand_policy
        with patch.object(policy, 'infer', wraps=policy.infer) as infer:
            self.start(hold_s=2.)
            self.assertEqual(self.c.status()['active_model'], 'xgoduck_headstand.onnx')
            self.assertEqual(list(infer.call_args.args[4]), [1., 0., 0.])
            self.assertEqual(list(infer.call_args.args[5]), [0.] * 4)
            self.run_for(1., INVERTED)
            self.assertGreater(self.c.status()['headstand']['balancing_s'], .9)
            self.assertEqual(self.c.recovery.phase, 'walk')  # Upside down is not a fall here.
            with patch.object(policy, 'reset_action_filter', wraps=policy.reset_action_filter) as reset:
                self.run_for(1.1, INVERTED)
                self.assertEqual(self.c.headstand_phase, 'down')
                self.assertEqual(list(infer.call_args.args[4]), [0., 0., 0.])
                reset.assert_not_called()  # One continuous action history in both directions.
        self.run_for(.6, UPRIGHT)
        self.assertEqual(self.c.headstand_phase, 'idle')
        self.assertEqual(self.c.status()['active_model'], 'xgoduck_walk.onnx')
        self.assertEqual(self.c.status()['headstand']['result'], 'completed')

    def test_filter_starts_at_measured_pose_and_uses_model_home(self):
        policy = self.c.headstand_policy
        # Trained zero pose: straight knees and 22 degree ankles, not the runtime pose.
        self.assertAlmostEqual(float(policy.home_deg[3]), 0., delta=.5)
        self.assertAlmostEqual(float(policy.home_deg[4]), 22., delta=.1)
        angles = [v + 3. for v in controller.DEFAULT_DEG]
        seen = []
        def infer(*_args, **_kwargs):
            seen.append(policy._act_filt.copy())
            return policy._act_filt.copy()
        with patch.object(policy, 'infer', side_effect=infer):
            self.access.web_headstand('up')
            for _ in range(30):
                self.run_for(.02, UPRIGHT, angles=angles)
                if seen:
                    break
        expected = np.radians(np.array(angles)[controller.POLICY_INDEX] - policy.home_deg)
        np.testing.assert_allclose(seen[0], expected, atol=.003)

    def test_handoff_to_walk_keeps_the_last_target(self):
        self.start(hold_s=.5)
        self.run_for(.6, INVERTED)
        walk, before = self.c.policy, None
        seeds = []
        real = walk.infer
        def infer(*args, **kwargs):
            if not seeds:
                seeds.append(walk.home_deg + np.degrees(walk.action_scale * walk._act_filt))
            return real(*args, **kwargs)
        hs = self.c.headstand_policy
        with patch.object(walk, 'infer', side_effect=infer):
            self.run_for(.6, UPRIGHT)
        before = hs.home_deg + np.degrees(hs._act_filt)
        np.testing.assert_allclose(seeds[0], before, atol=.01)

    def test_never_inverted_and_lost_balance_come_back_down(self):
        self.start()
        self.run_for(controller.HEADSTAND_ENTER_TIMEOUT_S + .1, UPRIGHT)
        self.assertEqual(self.c._headstand_result, 'enter_timeout')
        self.assertNotEqual(self.c.headstand_phase, 'up')
        self.run_for(1.5, UPRIGHT)
        self.start()
        self.run_for(.5, INVERTED)
        self.run_for(.3, [1., 0., 0.])
        self.assertEqual((self.c.headstand_phase, self.c._headstand_result), ('down', 'balance_lost'))

    def test_failed_return_hands_over_to_getup(self):
        self.start(hold_s=.5)
        self.run_for(.6, INVERTED)
        lying = [1., 0., 0.]
        self.run_for(controller.HEADSTAND_EXIT_TIMEOUT_S + .1, lying)
        self.assertEqual((self.c.headstand_phase, self.c._headstand_result), ('idle', 'exit_timeout'))
        self.run_for(.3, lying)
        self.assertEqual(self.c.recovery.phase, 'getup')
        self.assertEqual(self.c.status()['active_model'], 'xgoduck_getup.onnx')

    def test_stays_up_until_asked_like_sitting(self):
        self.start()
        self.run_for(20., INVERTED)
        self.assertEqual(self.c.headstand_phase, 'up')
        self.assertIsNone(self.c.status()['headstand']['hold_seconds'])
        self.access.web_headstand('down')
        self.run_for(.6, UPRIGHT)
        self.assertEqual((self.c.headstand_phase, self.c._headstand_result), ('idle', 'requested'))
        self.assertEqual(self.c.recovery.phase, 'walk')

    def test_safety_limit_ends_a_forgotten_headstand(self):
        self.start()
        self.run_for(.2, INVERTED)
        self.c._headstand_inverted_at -= controller.HEADSTAND_MAX_HOLD_S
        self.run_for(.04, INVERTED)
        self.assertEqual((self.c.headstand_phase, self.c._headstand_result), ('down', 'time_limit'))

    def test_wide_stance_is_not_handed_to_walk(self):
        # Real duck, 2026-12-22: hips at +15/-12 deg after landing, Walk fell 4 of 4 times.
        wide = list(controller.DEFAULT_DEG)
        wide[1], wide[6] = 15., -12.
        self.start(hold_s=.5)
        self.run_for(.6, INVERTED)
        self.run_for(1., UPRIGHT, angles=wide)
        self.assertEqual(self.c.headstand_phase, 'down')
        self.assertEqual(self.c.status()['active_model'], 'xgoduck_headstand.onnx')
        self.run_for(controller.HEADSTAND_STANCE_TIMEOUT_S, UPRIGHT, angles=wide)
        self.assertEqual((self.c.headstand_phase, self.c._headstand_result), ('idle', 'wide_stance'))
        self.assertEqual(self.c.recovery.phase, 'getup')
        self.assertEqual(self.c.status()['active_model'], 'xgoduck_getup.onnx')
        self.run_for(1.2, UPRIGHT)
        self.assertEqual(self.c.recovery.phase, 'walk')

    def test_other_actions_and_travel_are_blocked(self):
        self.start()
        for call in (self.c.start_pick, self.c.start_roulade, lambda: self.c.start_kick('left'),
                     lambda: self.c.set_sitstand('sit'), lambda: self.c.set_roller_mode(True),
                     lambda: self.c.set_mode('policy'), lambda: self.c.set_mode('hold'),
                     lambda: self.access.web_headstand('up')):
            with self.assertRaises(ValueError):
                call()
        self.c.command(twist=[.1, 0., 0.], head=[.5, 0., 0., 0.], mouth=20., source='web')
        self.assertEqual((self.c.twist, self.c.head, self.c.mouth), ([0.] * 3, [0.] * 4, 0.))
        self.assertFalse(self.access.movement_state(self.c.status())['movement_ready'])
        self.assertEqual(self.c.headstand_phase, 'up')

    def test_needs_upright_walk_mode_and_valid_hold(self):
        for hold in (0., 1000., math.nan):
            with self.assertRaises(ValueError):
                self.access.web_headstand('up', hold)
        with self.assertRaises(ValueError):
            self.access.web_headstand('sideways')
        with self.assertRaisesRegex(ValueError, 'no headstand'):
            self.access.web_headstand('down')
        self.c.set_mode('hold')
        with self.assertRaisesRegex(ValueError, 'shadow/policy'):
            self.access.web_headstand('up')

    def test_torque_off_is_immediate(self):
        self.start()
        self.run_for(.5, INVERTED)
        self.access.web_mode('off')
        self.assertEqual((self.c.headstand_phase, self.c.mode), ('idle', 'off'))

    def test_low_battery_comes_down_before_release(self):
        self.start()
        self.run_for(.5, INVERTED)
        def tick(gravity, seconds, until):
            for _ in range(round(seconds / .1)):
                self.now += .1
                self.feedback()
                self.c.filtered['grav'] = list(gravity)
                self.c.receive_diagnostics(wire.DIAGNOSTIC_V2.pack(b'DQD2', *([0] * 16), 6400))
                self.c.step()
                if self.c.action_preparation:
                    self.c._keep_warm_idle()
                if until():
                    return
            self.fail('condition not reached')
        tick(INVERTED, 8., lambda: self.c.headstand_phase == 'down')
        self.assertEqual(self.c._headstand_result, 'low_battery')
        self.assertEqual(self.c.mode, 'policy')
        tick(UPRIGHT, 4., lambda: self.c.sitstand_phase == 'sit')
        tick(UPRIGHT, 6., lambda: self.c.mode == 'off')

    def test_cockpit_toggles_and_stop_returns_to_standing(self):
        self.run_for(1.5, UPRIGHT)
        self.access.cockpit_motion(DRIVER, 1, 'headstand')
        self.prepare()
        self.run_for(.4, INVERTED)
        self.access.cockpit_motion(DRIVER, 2, 'stop')
        self.assertEqual((self.c.headstand_phase, self.c._headstand_result), ('down', 'stopped'))
        self.run_for(2., UPRIGHT)
        for sequence, kind in ((3, 'headstand'), (5, 'stand')):
            self.access.cockpit_motion(DRIVER, sequence, 'headstand')
            self.prepare()
            self.run_for(.4, INVERTED)
            self.access.cockpit_motion(DRIVER, sequence + 1, kind)
            self.assertEqual(self.c.headstand_phase, 'down')
            self.run_for(2., UPRIGHT)
            self.assertEqual(self.c.mode, 'policy')

    def test_gamepad_binding_toggles(self):
        pad = GamepadControl.__new__(GamepadControl)
        pad.controller = self.c
        self.assertEqual(pad._run_binding('headstand'), 'headstand')
        self.prepare()
        self.run_for(.4, INVERTED)
        pad._run_binding('headstand')
        self.assertEqual(self.c.headstand_phase, 'down')

    def test_lease_status_matches_full_status(self):
        self.start()
        light, full = self.c.lease_status()['headstand'], self.c.status()['headstand']
        self.assertEqual(light, {key: full[key] for key in light})


if __name__ == '__main__':
    unittest.main()
