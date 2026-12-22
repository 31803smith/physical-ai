# What your robot senses

## Background

Air and sound levels have a latest reading. A touch or clap is an event.
Start listening before it happens.

## Before you start

Use `pai robot ls` and `pai robot doctor` to check your target.
Use a physical lamp for the touch, clap and presence exercises.
Check for installed sensors with `pai topic ls`.

## Read the room

In terminal A:

```sh
pai topic sub air/state --once --timeout 10
pai topic sub ears/level --once
```

Look for particles (`pm2_5` in µg/m³), `co2_ppm`, `humidity` (%) and
`temperature` (°C inside the warm base). `feel` sums up CO₂ in one word.
Compare `level_db` with the room's quiet level, `floor_db`, when available.

## Catch a change

Start each listener before the matching action.

| Listener | Action |
| --- | --- |
| `pai topic sub controls/touch --once --timeout 60` | Stroke the head. Look for `head` in `source`. |
| `pai topic sub ears/sudden --once --timeout 60` | Clap and read `peak_db`. |
| `pai topic sub room/presence` | Step away and return. Watch `someone` change. Stop with Ctrl-C. |

## A nod for a pat

On a real lamp, [check the height](03-services.md) and clear space first. In A:

```sh
pai topic sub controls/pet --once --timeout 60 && pai service call body/mood '{"gesture":"nod"}' --timeout 20
```

Stroke back and forth across the head pads.

## Check

Watch for one nod in [Mirror](08-live-view.md). A touch alone won't trigger it.

Next → [Part 2: Physical Skills](../skills/01-on-your-lamp.md)
