"""Choreography of the one-leg show: time -> command for the one-leg policy.

Change the show here; the policy needs no retraining as long as
  p stays within -1 .. 1 and moves at most 3 per second,
  each leg is held at least 4 s and both feet stand at least 1.2 s in between.
p: -1 free leg stretched back and up, 0 half bent, +1 heel tucked in behind.
"""
import math

LEG_S = 12.0
STAND_S = 1.5
CYCLE_S = 2 * (LEG_S + STAND_S)

# The stance hip rests on its mechanical stop. Targets end 4 deg beyond the stops, as in
# training; further out the servo would push against the stop with almost full torque.
# Motor index -> (low, high) in degrees.
TARGET_LIMITS = {
    0: (-16.6, 29.8), 1: (-26.0, 26.0),  # left hip yaw, roll
    5: (-29.8, 16.6), 6: (-26.0, 26.0),  # right hip yaw, roll
    13: (-29.0, 29.0),  # head roll
}


def limit_targets(targets):
    """Motor-order targets in degrees, limited near the hip and head roll stops."""
    out = list(targets)
    for i, (low, high) in TARGET_LIMITS.items():
        out[i] = min(max(out[i], low), high)
    return out


def leg_pose(t):
    """Free-leg slider p over the seconds on one leg."""
    if t < 1.5:
        return 0.0  # lift off, leg half bent
    if t < 3.0:
        return -(t - 1.5) / 1.5  # stretch back
    if t < 5.0:
        return -1.0  # hold the arabesque
    if t < 7.4:
        return -0.65 - 0.35 * math.cos(2 * math.pi * (t - 5.0) / 0.8)  # three kicks
    if t < 9.4:
        return -1.0 + 0.95 * (1 - math.cos(math.pi * (t - 7.4) / 2.0))  # tuck the leg in
    if t < 10.6:
        return 0.9
    return 0.9 - 0.9 * min((t - 10.6) / 1.4, 1.0)


def show_twist(t):
    """[p, side, 0] at show time t; side +1 stands on the left leg, -1 on the right, 0 on both."""
    t = max(0.0, t) % CYCLE_S
    half = LEG_S + STAND_S
    side = 1.0 if t < half else -1.0
    t %= half
    return [leg_pose(t), side, 0.0] if t < LEG_S else [0.0, 0.0, 0.0]
