# One-leg show / Standwaage

The duck leans over its left foot, lifts the right leg, stretches it far back, kicks three
times behind itself, tucks the leg in and puts it down. Then it does the same on the other
leg. The show repeats until you end it. One policy, `python/xgoduck_oneleg.onnx`, moves all joints.

> **Locked for now (`LOCKED_TRICKS` in `python/controller.py`).** The current model balances with
> the free leg inside the trunk. The simulation did not check that contact, and the real duck cannot
> do it. A retrained model will replace it. Do not remove the lock before that.
>
> Trained and tested in simulation only so far. Use a flat, firm surface, keep the area free,
> stay close and have **Torque off** within reach. The duck can tip over sideways.

## Use

It works like Sit and Headstand: one press starts the show, the next press ends it.

- Control page (port 9527): **One-leg show**. While it runs, the button ends it.
- Mobile cockpit: **More → One-leg show**. **Stand up** and **Stop** end it too.
- Gamepad: bind a button to the one-leg show in the gamepad settings (unassigned by default).
- API: `POST /api/oneleg` with `{"action": "up"}` or `{"action": "down"}`. For timed tests,
  `"hold_s": 0.5 … 120` with `up` ends it by itself.

The duck must be standing upright in Walk mode (or in Inference only mode for a dry run).
Voice control cannot start it.

## What the runtime does

1. `up`: the policy gets `twist = [p, side, 0]` from `python/oneleg.py`. `side` is +1 on the left
   foot, -1 on the right, 0 on both. `p` sets the free leg: -1 stretched back and up, 0 half bent,
   +1 heel tucked in behind.
2. One round takes 27 s: 12 s on each leg, 1.5 s on both feet in between.
3. The trunk leans about 28° on purpose, which is close to the normal fall limit. While the show
   runs, a trunk angle of more than 53° for 0.1 s counts as a fall (`balance_lost`). The normal
   fall recovery then takes over.
4. Targets of the hip yaw, hip roll and head roll servos end 4° beyond their mechanical stops. The
   stance hip leans on its stop, and without this limit its servo would push with nearly full torque.
5. `down`: both feet go to the floor. Walk takes over under the same conditions as after a
   [headstand](headstand.md): upright, calm and with the feet in place.
6. After 120 s the show ends by itself to spare the servos.

`GET /api/status` → `oneleg` shows the progress. Results have the same names as for the headstand.

## Change the choreography

Edit `leg_pose()` in `python/oneleg.py`. The policy needs no retraining as long as `p` stays
within -1 … 1, moves at most 3 per second, each leg is held for 4 to 12 s and both feet stand for
at least 1.2 s in between.

Every pose keeps the free leg behind the duck. A knee pulled up in front leaves only 4 mm between
the centre of mass and the edge of the sole, against 6 to 11 mm behind, and the duck then puts its
foot down on grippy floors.

## Kurz auf Deutsch

**Derzeit gesperrt**, bis das neu trainierte Modell da ist: Beim jetzigen Modell steckt das freie
Bein in der Simulation im Rumpf.

Knopf **One-leg show** auf der Steuerseite, im Handy-Cockpit oder auf einer frei belegbaren
Gamepad-Taste. Ein Druck startet das Kunststück, der nächste beendet es. Die Ente steht
abwechselnd auf dem linken und rechten Bein, streckt das freie Bein weit nach hinten, kickt
dreimal und zieht es an. Bitte auf ebenem, festem Boden und mit der Hand in der Nähe.
