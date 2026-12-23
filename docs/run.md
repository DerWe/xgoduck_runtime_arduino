# Run mode / Rennen

With run mode on, pushing the stick forward makes the duck run instead of walk. A second policy,
`python/xgoduck_run.onnx`, drives while the stick points forward. Standing, walking backwards or
sideways and turning on the spot stay with the walking policy.

> **Locked for now (`LOCKED_TRICKS` in `python/controller.py`).** The current model runs lopsided in
> a deep squat and its shin grazes the trunk. A retrained model will replace it.
>
> Trained and tested in simulation only so far. Start on a flat, grippy floor with at least 3 m of
> free space, walk beside the duck and have **Torque off** within reach. A fall at full speed is
> harder than a fall while walking.

## Use

- Control page (port 9527): **Run mode** switch next to the skating switch, then drive as usual.
- Mobile cockpit: **More → Run mode**.
- Gamepad: bind a button to **Toggle run mode** (unassigned by default).
- API: `POST /api/run` with `{"enabled": true}` or `{"enabled": false}`.

Run mode is off after every start. It cannot be combined with skating. Voice control always walks.

## What the runtime does

1. The forward stick sets a running speed from `RUN_VMIN` (0.35 m/s) to `RUN_VMAX` (0.6 m/s at full
   stick), both in `python/controller.py`. The speed changes by at most 0.8 m/s².
2. When the stick is released, the duck brakes on the running policy, stands on it for 0.6 s and
   then hands over to Walk. The targets fade from one policy to
   the other within 0.8 s (`RUN_BLEND_S`), because the duck brakes into a deep lunge. Stopping from full
   speed takes about 2 s, and the duck ends up turned 30-40° to the left.
3. When a run starts, the running policy continues from the last servo targets of Walk.
4. [Obstacle avoidance](forward-avoidance.md) limits the running speed too. Its distances grow with
   speed: at 0.6 m/s it stops the duck 40 cm before an obstacle. Without a working sensor nothing
   stops the duck.
5. Pick, roulade, kicks, sit, headstand and the one-leg show have to wait until the duck has stopped.
6. While running, the tilt estimate relies on the gyro for longer (`RUN_GRAVITY_TAU`, 2 s instead of
   0.3 s). Foot impacts otherwise make the runtime believe the trunk leans about 8° too far back.
7. A fall ends the run, and the normal get-up follows.

`GET /api/status` → `run` shows `enabled`, `active`, `speed` and `max_speed`.

## Simulation results

These numbers belong to the locked model. Contact between the legs and the trunk was not simulated.

This runtime drove simulated ducks: 32 per condition, two runs of 5 s at full stick with a stop after
each. "Clean" means both runs at speed, no fall, no get-up, upright at the end. Unless noted: servo
delay 55 ms, sole friction 1.0.

| Condition | Clean |
|---|---|
| Servo delay 20 / 50 / 70 ms | 32 / 31 / 31 of 32 |
| Sole friction 0.6 / 1.2 | 32 / 31 of 32 |
| Light pushes | 31 of 32 |
| IMU mounted up to 4° off | 32 of 32 |
| Servo centres up to ±0.05 rad off | 31 of 32 |
| Floor sloping 2° | 32 of 32 |

Full stick gives about 0.55 m/s, against about 0.14 m/s for Walk at its normal stick limit. Both feet
are off the floor for about 20 % of the time.

Running is hard on the hardware. Joints reach about 11 rad/s, close to the no-load speed of the
servos (about 12), so a low battery makes the duck slower and less stable. Feet land with up to about
46 N, roughly six times the body weight. Keep runs short, and check screws and servo temperature
between them.

Known limits: the duck turns 30-40° to the left while stopping, and below 0.3 m/s the running policy
only stands.

## Kurz auf Deutsch

**Derzeit gesperrt**, bis das neu trainierte Modell da ist: Das jetzige rennt schief und zu tief.

Schalter **Run mode** auf der Steuerseite oder im Handy-Cockpit einschalten, dann wie gewohnt
fahren: Stick nach vorne heißt jetzt rennen. Loslassen bremst, danach übernimmt wieder das normale
Laufen. Bitte zuerst auf ebenem, griffigem Boden mit viel Platz testen und nebenhergehen.
