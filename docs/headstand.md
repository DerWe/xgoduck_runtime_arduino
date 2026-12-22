# Headstand / Kopfstand

The duck goes from standing into a headstand, balances on the flat top of its
head and comes back to standing. One policy, `python/xgoduck_headstand.onnx`,
does all three parts.

> The policy was trained and tested in simulation only. For the first attempts
> use a flat, slightly soft surface (thin rubber or desk mat), keep the area
> free, stay close and have **Torque off** within reach.

## Use

- Control page (port 9527): **Headstand**. The button then reads **End headstand**.
- Mobile cockpit: **More → Headstand**. **Headstand**, **Stand up** and **Stop**
  all bring the duck back to its feet.
- Gamepad: bind a button to **Headstand** in the gamepad settings (unassigned by default).
  Pressing it again, or pressing Walk, ends the headstand.
- API: `POST /api/headstand` with `{"action": "up"}`, optionally
  `"hold_s": 0.5 … 15` (default 5), or `{"action": "down"}`.

The duck must be standing upright in Walk mode (or in Inference only mode for a dry run).
Voice control cannot start a headstand, so a misheard sentence never tips the duck over.

## What the runtime does

1. `up`: the policy gets `twist = [1, 0, 0]`. Its action filter (α 0.22) starts at the
   measured joint angles. Fall detection pauses, since being upside down is intended.
2. The hold time counts from the moment the body is inverted.
3. `down`: same policy, `twist = [0, 0, 0]`, action history kept.
4. After 0.4 s upright and calm, the walking policy takes over from the last target.

`GET /api/status` → `headstand` shows `phase` (`idle`, `up`, `down`), `balancing_s` and `result`:

| `result` | Meaning |
| --- | --- |
| `completed` | Hold time reached |
| `requested`, `stopped` | Ended by the user |
| `enter_timeout` | Not inverted within 6 s |
| `balance_lost` | Tipped out of the headstand |
| `low_battery` | Low-voltage protection: returns to standing, sits, releases torque |
| `exit_timeout` | Not standing 6 s after `down`; the normal get-up policy takes over |

Walking, head, beak and other actions are blocked meanwhile. **Torque off** always works
immediately, and the duck then falls over. No firmware update is needed.

## Kurz auf Deutsch

Knopf **Headstand** auf der Steuerseite, im Handy-Cockpit oder auf einer frei belegbaren
Gamepad-Taste. Nach 5 s Balance (einstellbar bis 15 s) stellt sich die Ente von selbst
wieder hin; ein zweiter Druck beendet den Kopfstand früher. Erste Versuche bitte auf
einer dünnen, ebenen Matte und mit der Hand in der Nähe.
