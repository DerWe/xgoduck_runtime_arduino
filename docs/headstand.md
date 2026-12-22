# Headstand / Kopfstand

The duck goes from standing into a headstand, balances on the flat top of its
head and comes back to standing. One policy, `python/xgoduck_headstand.onnx`,
does all three parts.

> Use a flat, slightly soft surface, keep the area free, stay close and have
> **Torque off** within reach. The duck can still tip over sideways.

## Use

It works like Sit: one press goes up and the duck stays there, the next press brings it
back to its feet.

- Control page (port 9527): **Headstand**. The button then reads **End headstand**.
- Mobile cockpit: **More → Headstand**. **Headstand**, **Stand up** and **Stop**
  all bring the duck back to its feet.
- Gamepad: bind a button to **Headstand** in the gamepad settings (unassigned by default).
  Pressing it again, or pressing Walk, ends the headstand.
- API: `POST /api/headstand` with `{"action": "up"}` or `{"action": "down"}`. For timed
  tests, `"hold_s": 0.5 … 120` with `up` comes back by itself after that time.

The duck must be standing upright in Walk mode (or in Inference only mode for a dry run).
Voice control cannot start a headstand, so a misheard sentence never tips the duck over.

## What the runtime does

1. `up`: the policy gets `twist = [1, 0, 0]`. Its action filter (α 0.22) starts at the
   measured joint angles. Fall detection pauses, since being upside down is intended.
2. There is no hold time. Only a safety limit of 120 s ends a forgotten headstand,
   because the neck servo carries load all the time.
3. `down`: same policy, `twist = [0, 0, 0]`, action history kept.
4. The walking policy takes over from the last target after 0.4 s upright and calm **with
   the feet in place** (hip yaw and roll within 8° of the standing pose). Walk cannot pull
   wide feet together on a grippy floor and falls. If the feet are still wrong after 2 s,
   the get-up policy steps them into place first.

`GET /api/status` → `headstand` shows `phase` (`idle`, `up`, `down`), `balancing_s` and `result`:

| `result` | Meaning |
| --- | --- |
| `completed` | Optional hold time reached |
| `requested`, `stopped` | Ended by the user |
| `time_limit` | Safety limit of 120 s reached |
| `wide_stance` | Standing, but with the feet too wide: the get-up policy takes over |
| `enter_timeout` | Not inverted within 6 s |
| `balance_lost` | Tipped out of the headstand |
| `low_battery` | Low-voltage protection: returns to standing, sits, releases torque |
| `exit_timeout` | Not standing 6 s after `down`; the normal get-up policy takes over |

Walking, head, beak and other actions are blocked meanwhile. **Torque off** always works
immediately, and the duck then falls over. No firmware update is needed.

## Kurz auf Deutsch

Knopf **Headstand** auf der Steuerseite, im Handy-Cockpit oder auf einer frei belegbaren
Gamepad-Taste. Es funktioniert wie das Sitzen: Ein Druck startet den Kopfstand, der
nächste löst ihn wieder auf. Nur wenn er vergessen wird, endet er nach 2 Minuten von
selbst, weil der Hals-Servo dauernd belastet ist. Bitte auf ebenem, leicht weichem
Untergrund und mit der Hand in der Nähe.
