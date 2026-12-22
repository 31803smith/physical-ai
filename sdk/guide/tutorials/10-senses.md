# What your robot senses

## Background

Read the room, then give the lamp a voice when the air turns stuffy.
A reading left over from startup shouldn't make it speak.

## Before you start

Use a physical lamp with touch, microphone, presence and air sensors.
Check available readings with `pai topic ls` before running the program.

## Listen, then react

Save as `10-senses.py`. Run `python 10-senses.py` in terminal A.

```python
import pai

with pai.connect():
    air = pai.latest("air/state", timeout=10)
    print("Air:", air)
    print("Sound (dBFS):", pai.latest("ears/level", timeout=5)["level_db"])

    with pai.listen("controls/touch") as touches, pai.listen("controls/pet") as pets:
        print("Stroke the head")
        print("Touch:", next(touches)["source"])
        print("Pet:", next(pets)["contact_id"])

    with pai.listen("ears/sudden") as sounds:
        print("Clap")
        print("Peak (dBFS):", next(sounds)["peak_db"])

    with pai.listen("room/presence") as room:
        print("Leave and come back")
        next(m for m in room if m["someone"] is False)
        next(m for m in room if m["someone"] is True)
        print("Someone arrived")

    with pai.listen("air/state") as readings:
        print("Waiting for fresh air")
        next(m for m in readings if m["feel"] in ("fresh", "fine"))
        print("Waiting for stuffy air")
        next(m for m in readings if m["feel"] in ("stuffy", "very_stuffy"))
        reply = pai.say("It's getting stuffy. Shall we open a window?")
        print("Voice:", reply["outcome"])
```

## Check

Stroke the head pads, clap, then step away and return when prompted.
The last two lines depend on an actual change in the air reading.
For repeatable tests, script room inputs in a [practice environment](../create-environment.md).

Terminal A prints:

```text
Air: <reading>
Sound (dBFS): <level>
Stroke the head
Touch: head
Pet: <contact>
Clap
Peak (dBFS): <peak>
Leave and come back
Someone arrived
Waiting for fresh air
Waiting for stuffy air
Voice: spoken
```

Look for PM2.5 (`pm2_5`, µg/m³), CO₂ (`co2_ppm`), humidity (%) and
temperature (°C inside the base). `feel` describes the CO₂ reading.
[Mirror](cli/08-live-view.md) shows the spoken line once.

On a lamp, follow the prompts and let the air change naturally. Ctrl-C stops the wait.

Next → [Part 4: Build full programs](../../README.md#part-4-build-full-programs)
