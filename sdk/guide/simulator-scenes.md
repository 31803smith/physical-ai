# Play a moment on your virtual lamp

Try [local practice](environments.md) for a complete environment with a starter.
To play a built-in scene directly, select a virtual robot and use its simulator services.

```sh
pai robot new lamp studio
pai robot use studio
pai service call sim/scene '{"scene":"open-office"}'
pai service call sim/play '{"moment":"desk-greeter","speed":2,"example":true}'
pai topic sub sim/stage
```

Sam stops by during a design review. Watch the stage messages and press Ctrl-C
to stop listening. Send `{}` to `sim/scene` or `sim/play` to list places or moments.
To end playback early run `pai service call sim/play '{"stop":true}'`.
The examples below are for a virtual robot only.

| Place | Moment | What happens |
| --- | --- | --- |
| `home-office-morning` | `focus-timer` | Ask for a focus round, work, take a break and return. |
| `open-office` | `do-not-disturb` | A colleague passes by, then Mai stops to talk. |
| `open-office` | `desk-greeter` | Sam leaves a message at your empty desk. |
| `meeting-room` | `meeting-sidekick` | A call starts. Kim checks the ring before opening the door. |
| `home-office-night` | `build-light` | A build fails, runs again and passes. |
| `home-office-night` | `rubber-duck` | You explain a bug out loud and pause for a question. |
| `open-office` | `agent-check-in` | Ask what the coding agent is doing, then hear when it finishes. |
| `open-office` | `ask-the-handbook` | Ask company questions the team handbook answers, and one it doesn't. |
| `meeting-room` | `fresh-air-break` | CO2 climbs in a long meeting until a break lets fresh air in. |
| `meeting-room` | `pitch-practice` | Rehearse a pitch while the robot plays a customer. |
| `kitchen-counter` | `recipe-steps` | Cook a recipe one step at a time, with a timer. |
| `kitchen-counter` | `onion-check` | Ask whether the onion is done, twice. |
| `kitchen-counter` | `calorie-coach` | Sit down with dinner, then dessert, and hear what's left of today's goal. |

[Rooms at work and in the kitchen](tutorials/work-and-kitchen-rooms.md) walks through these in Mirror.

## Try one input

```sh
pai service call sim/sense '{"sense":"people","value":"1"}'
pai service call sim/sense '{"sense":"hear","value":"Hey Lamp, are you there?"}'
pai service call sim/sense '{"sense":"hear","value":"knock"}'
pai service call sim/sense '{"sense":"touch","value":"push"}'
pai service call sim/sense '{"sense":"air","value":"stuffy"}'
```

Publishing a sense yourself takes over that topic until the next scene or Play.
Use the regular simulator for scenes. The `--fast` test bridge skips the room clock
and player. Set `speed` in the `sim/play` request to change playback speed.

## Follow room time

After `pai.connect()`, `pai.now()` returns seconds on the simulator's clock and
`pai.sleep(seconds)` follows its pauses and speed changes. With a real lamp or
without a connection they use the computer's clock. Use differences between
readings to measure time.

```python
import pai

with pai.connect():
    start = pai.now()
    pai.sleep(25 * 60)
    print(round(pai.now() - start), "seconds passed")
```

In the morning focus round, the room advances 24 minutes in eight seconds
and skips another 55 seconds just before the break. The lamp's own gestures
still take their usual time.

## Add your own moment

Save this as `my-desk.json`. It adds a moment to an existing place.

```json
{
  "scene": 1,
  "in": "open-office",
  "moments": [{
    "name": "knock-at-the-desk",
    "title": "A visitor knocks",
    "lasts": 12,
    "steps": [
      {"at": 1, "who": "mai", "do": "walk", "to": "across", "takes": 3, "shot": "visit"},
      {"at": 5, "who": "mai", "do": "knock"},
      {"at": 7, "who": "mai", "do": "say", "to": "lamp", "text": "Hello!", "takes": 1},
      {"at": 9, "who": "mai", "do": "walk", "to": "away", "takes": 3}
    ],
    "goals": [
      {"say": "Greet Mai", "from": 5, "to": 12, "topic": "voice/said"}
    ]
  }]
}
```

```sh
pai service call sim/scene "$(cat ./my-desk.json)"
pai service call sim/play '{"moment":"knock-at-the-desk"}'
```

The greeting goal needs a response from your program. A custom file only
supplies data. Only bundled moments can run the PhysicalAI SDK's examples.

To make a new place, copy [the morning office](../scenes/home-office-morning.json)
and change its name and title. Spots specify x and z in metres and a facing
angle in degrees. Steps use seconds from the start of playback, in time order.
Keep each file within 64 KB, with up to 200 props and 12 people.

The PhysicalAI SDK reads [the scene folder](../scenes/) and packages the files with the wheel.
See [the meeting](../scenes/meeting-sidekick.json) for a branch based on
`light/drawn` and [the build](../scenes/build-light.json) for work events.
The simulator keeps the latest calendar, build, review, agent and handbook
(`work/docs`) updates, the recipe (`kitchen/recipe`), the day's food goal
(`health/today`) and `camera/caption`, which says in words what the simulated
camera shows in place of a vision model. Each `work/mail` message is a one-time event.

A goal with `"mentions": ["break", "fresh air"]` passes only when the robot's
`voice/said` text contains one of those words, in any case.

`"after": "photo/take"` counts only what comes once that topic has been sent,
such as a message with the photo after the photo. Add `"first": true` and only
the first message on the topic after each `after` is judged: `"topic":
"world/state", "after": "photo/take", "first": true` reads the state that comes
right after each photo, not one that comes later.

## Connect a client

Call `sim/scene` or `sim/play` with `{}` for the corresponding list. Send
`{"scene":"open-office"}` or a whole scene file to `sim/scene`. Send
`{"moment":"desk-greeter","speed":2,"example":true}` to `sim/play`.
Use `{"pause":true}`, `{"pause":false}` or `{"stop":true}` on the same service.

The kept `sim/scene` topic contains the resolved file. Watch `sim/stage` for
people, moves, doors, screens, elapsed time, captions, shots and goal results.
The kept `sim/clock` topic gives elapsed room seconds in `s`, the current
`rate` and a display `time`. These controls are local to the simulator.
