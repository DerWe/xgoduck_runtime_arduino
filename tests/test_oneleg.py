"""One-leg show: shares phases, interlocks and the hand-over with the headstand."""
import unittest
from unittest.mock import patch

import test_headstand as base
import controller
import oneleg
from gamepad import GamepadControl

UPRIGHT, LEANING, FALLEN = [0., 0., -1.], [0., .47, -.88], [0., 1., 0.]


class OneLegTest(unittest.TestCase):
    feedback = base.HeadstandTest.feedback
    make_motion = base.HeadstandTest.make_motion
    battery_tick = base.HeadstandTest.battery_tick

    def setUp(self):
        base.HeadstandTest.setUp(self)
        unlocked = patch.object(controller, 'LOCKED_TRICKS', ())  # The mechanism stays tested while locked.
        unlocked.start()
        self.addCleanup(unlocked.stop)

    run_for = base.HeadstandTest.run_for
    prepare = base.HeadstandTest.prepare

    def start(self, **kwargs):
        self.assertTrue(self.access.web_oneleg('up', **kwargs)['preparing'])
        self.prepare()
        self.assertEqual((self.c.headstand_phase, self.c.balance_trick), ('up', 'oneleg'))

    def test_locked_show_does_not_start(self):
        with patch.object(controller, 'LOCKED_TRICKS', ('oneleg',)):
            with self.assertRaisesRegex(ValueError, 'locked'):
                self.access.web_oneleg('up')
        self.assertIsNone(self.c.action_preparation)
        self.assertEqual(self.c.headstand_phase, 'idle')

    def test_choreography_respects_the_trained_limits(self):
        step, previous = .02, None
        sides = []
        for k in range(round(2 * oneleg.CYCLE_S / step)):
            p, side, zero = oneleg.show_twist(k * step)
            self.assertEqual(zero, 0.)
            self.assertLessEqual(abs(p), 1.)
            if previous and previous[1] == side != 0.:
                self.assertLessEqual(abs(p - previous[0]), 3. * step + 1e-9)
            if not sides or sides[-1][0] != side:
                sides.append([side, 0])
            sides[-1][1] += step
            previous = (p, side)
        self.assertEqual([s for s, _ in sides[:4]], [1., 0., -1., 0.])
        for side, seconds in sides[:-1]:
            self.assertGreaterEqual(seconds, 4. if side else 1.2)

    def test_targets_stay_near_the_joint_stops(self):
        wild = [90.] * 15
        limited = oneleg.limit_targets(wild)
        self.assertEqual({i for i in range(15) if limited[i] != 90.}, set(oneleg.TARGET_LIMITS))
        self.assertEqual([limited[1], limited[6], oneleg.limit_targets([-90.] * 15)[1]], [26., 26., -26.])
        policy = self.c.oneleg_policy
        self.start()
        with patch.object(policy, 'action_to_deg', return_value=wild):
            self.run_for(.1, LEANING)
        self.assertEqual(self.c.last_action[1], 26.)

    def test_show_runs_until_asked_and_returns_to_walk(self):
        policy = self.c.oneleg_policy
        with patch.object(policy, 'infer', wraps=policy.infer) as infer:
            self.start()
            self.assertEqual(self.c.status()['active_model'], 'xgoduck_oneleg.onnx')
            seen = set()
            for _ in range(30):
                self.run_for(1., LEANING)
                seen.add(infer.call_args.args[4][1])
            self.assertEqual(seen, {1., 0., -1.})
            self.assertEqual(self.c.recovery.phase, 'walk')  # Leaning 28 deg is not a fall here.
            status = self.c.status()
            self.assertTrue(status['oneleg']['active'])
            self.assertFalse(status['headstand']['active'])
            self.assertGreater(status['oneleg']['balancing_s'], 25.)
            self.access.web_oneleg('down')
            self.run_for(.1, LEANING)
            self.assertEqual(list(infer.call_args.args[4]), [0., 0., 0.])
        self.run_for(.6, UPRIGHT)
        self.assertEqual((self.c.headstand_phase, self.c._headstand_result), ('idle', 'requested'))
        self.assertEqual(self.c.status()['active_model'], 'xgoduck_walk.onnx')

    def test_fall_goes_to_getup(self):
        for asked_down in (False, True):
            self.start()
            self.run_for(1., LEANING)
            if asked_down:
                self.access.web_oneleg('down')
            self.run_for(.14, FALLEN)
            self.assertEqual((self.c.headstand_phase, self.c._headstand_result), ('idle', 'balance_lost'))
            self.run_for(.3, FALLEN)
            self.assertEqual(self.c.recovery.phase, 'getup')
            self.run_for(3., UPRIGHT)
            self.assertEqual(self.c.recovery.phase, 'walk')

    def test_limits_and_hold(self):
        self.start(hold_s=2.)
        self.run_for(2.1, LEANING)
        self.assertEqual((self.c.headstand_phase, self.c._headstand_result), ('down', 'completed'))
        self.run_for(1., UPRIGHT)
        self.start()
        self.c._headstand_since -= controller.HEADSTAND_MAX_HOLD_S
        self.run_for(.04, LEANING)
        self.assertEqual(self.c._headstand_result, 'time_limit')

    def test_headstand_and_oneleg_exclude_each_other(self):
        self.start()
        with self.assertRaises(ValueError):
            self.access.web_headstand('up')
        with self.assertRaisesRegex(ValueError, 'no headstand'):
            self.access.web_headstand('down')
        for call in (self.c.start_pick, self.c.start_roulade, lambda: self.c.set_sitstand('sit'),
                     lambda: self.c.start_kick('left'), lambda: self.c.set_mode('hold')):
            with self.assertRaises(ValueError):
                call()
        self.assertFalse(self.access.movement_state(self.c.status())['movement_ready'])
        self.assertEqual(self.c.headstand_phase, 'up')
        self.access.web_oneleg('down')
        self.run_for(1., UPRIGHT)
        self.access.web_headstand('up')
        self.prepare()
        self.assertEqual(self.c.status()['active_model'], 'xgoduck_headstand.onnx')

    def test_cockpit_and_gamepad_toggle(self):
        self.run_for(1.5, UPRIGHT)
        for n, end in enumerate(('oneleg', 'stand', 'stop')):
            self.access.cockpit_motion(base.DRIVER, 2 * n + 1, 'oneleg')
            self.prepare()
            self.run_for(.4, LEANING)
            self.assertEqual(self.c.balance_trick, 'oneleg')
            self.access.cockpit_motion(base.DRIVER, 2 * n + 2, end)
            self.assertEqual(self.c.headstand_phase, 'down')
            self.run_for(2., UPRIGHT)
        pad = GamepadControl.__new__(GamepadControl)
        pad.controller = self.c
        self.assertEqual(pad._run_binding('oneleg'), 'oneleg')
        self.prepare()
        self.assertEqual(pad._run_binding('walk'), 'oneleg')
        self.assertEqual(self.c.headstand_phase, 'down')

    def test_lease_status_matches_full_status(self):
        self.start()
        light, full = self.c.lease_status(), self.c.status()
        for trick in ('oneleg', 'headstand'):
            self.assertEqual(light[trick], {key: full[trick][key] for key in light[trick]})


if __name__ == '__main__':
    unittest.main()
