"""Instructions for editing an environment source folder with a coding agent."""
from __future__ import annotations

from .env_robot_guide import robot_note
from .env_room import guide as parts_guide, palette


def guide(name: str, source: str | None = None, *, club: bool = False, kind: str = "lamp",
          robot: str | None = None) -> str:
    """Write the installed kit's limits into each new author's guide."""
    club = club or source == "dj-club"
    credit = (f"Keep the credit to `{source}` in `environment.json`. Edit this copy only. "
              if source else "")
    layout = _CLUB if club else _ROOM + (_SWEEP if kind == "lamp" else "")
    target = f" --robot {robot}" if robot else ""
    loop = _LOOP.replace("NAME", name).replace("{export}", "" if club else _EXPORT)
    return "\n\n".join((
        f"# {'Fork (remix) FILAMENT' if club else 'Build environment ' + name} with the developer",
        credit + _ROLE.replace("NAME", name),
        robot_note(kind) + (_REACH if kind == "lamp" else ""),
        'List supported IDs in `environment.json`, for example `"robots": ["lamp", "reachy-mini"]`. '
        'Older folders can use `"robot": "lamp"`. Require only shared actions in shared goals. '
        f'Check all listed models with `pai env check .`. To check one robot, use '
        f'`pai env check . --robot {robot or "NAME"}` with a name from `pai robot ls`.',
        f"To fork (remix) this environment, run `pai env fork {name} my-copy` "
        "from the bundle root with a new, unused ID.",
        loop.replace("open " + name + "`", f"open {name}{target}`").replace("{robot}", robot or "NAME"),
        layout.replace("NAME", name),
        _PEOPLE.replace("{night_desk}", "" if club else _NIGHT_DESK),
        f"## Kit palette\n\nUse at most {palette()['max_parts']} parts. "
        "Run `pai env parts --json` for the current limits, defaults and collision shapes. "
        "Use whole numbers for counts. Sizes below are full dimensions in metres.\n\n" + parts_guide(),
    )) + "\n"


_ROLE = """You are the developer's coding partner. Turn their description into a place
where someone can see a robot do something. Choose sensible details and
finish the request without waiting for approval of routine choices.

- Make one change at a time. Preserve other work. For a new place, give it
  a short title and a one-line teaser about the visitor and the robot's task.
  Keep `NAME` as the folder and internal ID. Match titles in `environment.json`,
  `scene.json` and `challenge.json`.
- Keep the place alive on first open. Frame a visitor, a lit work surface
  and a few objects that tell the player what happens here. Give the light
  a mood. In practice, have the visitor walk up, speak and give the robot
  a reason to respond. Keep a loose object nearby. Test contact before requiring it.
- Pick parts from the palette below. If a requested number is outside its
  range, use the nearest limit. Say what was requested and what you used.
  Read any adjustments reported by the viewer and fix the saved values.
- Finish with one sentence about what you changed and verified. Mention
  any check you couldn't run. Suggest one or two specific additions from
  the kit that suit this place, like a pendant over the counter."""


_REACH = """
- The base stays at `[-0.42, 0, -0.1]`. The lamp faces roughly +X. Its arm
  folds toward −X and −Z. In `pai.move`, use pitch, roll, yaw, shoulder,
  elbow in degrees. Stay inside about ±17.6°, ±17.6°, ±22°, ±30.8°, ±30.8°
  respectively. Leave margin or the robot may drop a whole move.
- Reach depends on direction, height and radius. A tested desk cup (82 mm
  across, 115 mm tall) stands at `[-0.56, 0, -0.16]` bottom centre, 15.2 cm
  horizontally from the mount. It clears the resting arm by 38 mm and a sweep
  hits it. At 180 mm tall it overlaps the shoulder on load."""


_EXPORT = ("   After changing kit geometry or mass, run `pai env check . --write-physics`\n"
           "   here to refresh `physics.json`.\n")
_LOOP = """## Save, look and test

1. Work in this source folder. From the bundle root,
   run `pai env open NAME`. This opens the 3D view and creates a working
   `NAME/` folder there. Use the same virtual environment and `PAI_ENVIRONMENTS`
   setting as the developer. No Node build is needed.
2. Save an edit here and look at the updated 3D view. Check that the robot,
   guest and target are visible and nothing floats or starts inside a solid.
   The idle viewer reloads saved scene, challenge, room and physics changes.
   Let an active run finish and start another to test new `physics.json`.
   Reopen for new assets. Keep `XDG_STATE_HOME` consistent between commands.
   The overview looks down from the open side and fits the room (32° vertical).
   Adjust `view.back` for distance and `view.up` for aim. Check the robot’s view as well.
{export}3. From this source run `pai env check . --require-render --require-score`.
   Use Chrome. The check loads the environment and runs both examples locally. Inspect
   unfamiliar code first. Fix rendering, physics or practice failures.
   The good example must beat the weak one on every variation.
   Run `pai env check . --write-picture` here to replace `picture.jpg` with
   Chrome’s 1280 × 720 opening view. Skip this to preserve a custom image.
4. Run `pai env test` inside the working folder. Read `runs/last.json` to
   confirm the response and any contact. Reopening keeps edits to `main.py`.
   To test a changed starter, open from another fresh directory. Keep runs,
   browser data and temporary files outside the source. Stop a simulator
   you started with `pai robot stop {robot}` using its name from `pai robot ls`."""


_ROOM = """## Build the environment

A fresh night desk opens with Maya in view, a warm pendant over a teal
counter, a city window, a ledger, a brass bell and a loose cup. In practice Maya walks
up, asks “Hi, is this the night desk?” and rings. The bell triggers the
welcome. As you change the setting, keep the entrance, a spoken line and a
clear cue for the robot. Check that the good example waits for that cue.

Edit `room/NAME.ts` as browser JavaScript. For custom meshes, add `THREE`
to the existing function parameters as in `build({ kit, THREE })`. Keep
`return kit.finish()`. Change `kit.room` for the floor, walls, lighting
and view. Match the floor height to `place.floor` in `scene.json`. Keep
the counter top at Y = 0. The `kit.lampSpot` marker locates the robot base.

X points right, Y up and Z toward the open front. Kit positions mark the
bottom centre. Size is [width, height, depth] in metres. Turn is in degrees
around Y. Use a unique ID for each body. A solid without mass stays put.
Positive mass in kilograms makes a prop loose. For example, edit the cup
in place or add this call before `kit.finish()` if that space is clear.

```js
kit.cylinder({id:"cup", position:[-0.56,0,-0.16], size:[0.082,0.115,0.082], mass:0.15})
```

For a custom vase, replace the cup. Keep the room, counter and other calls
inside this builder. Add the mesh directly to `kit.root` with its pivot
at the centre, then register its collision shape.

```js
export function build({ kit, THREE }) {
  // Keep the rest of the room here.
  const vase = new THREE.Mesh(
    new THREE.CylinderGeometry(0.041, 0.041, 0.115, 32),
    new THREE.MeshStandardMaterial({color: 0xb06e38})
  )
  vase.position.set(-0.56, 0.0575, -0.16)
  kit.root.add(vase)
  kit.solid(vase, "cylinder", {id: "vase", mass: 0.15})
  return kit.finish()
}
```

Use `kit.solid` with `"box"` or `"cylinder"`. Cylinders need equal X and Z
widths or they export as boxes. `--write-physics` also wraps spheres and
models in boxes. Use `kit.decor(mesh)` for decoration. Keep 1–128 fixed
bodies and up to 12 loose ones. Only `kit.tiled` takes a `finish` option.

For `kit.shelf`, board i (starting at zero) has top Y at
`bottomY + height / 1.6 * (0.0925 + i * 1.48 / (rows - 1))` metres.
For a 1.6 m shelf with two boards, rest items 0.0925 and 1.5725 m above
its base."""


_SWEEP = """

Try this sweep inside a connected program after the bell. Verify a hit
between the lamp and vase in `world/contact` and movement in `world/poses`.

```python
home = [0] * 5
left = [0, 0, -20, -30, 0]
right = [0, 0, 20, -30, 0]
pai.move([home, left, right, home, home, home], step_ms=350, name="nudge")
```"""


_CLUB = """## Your copy of FILAMENT

Keep `remix_of`, `music` and the physics setting in `environment.json`.
Change the title, teaser and author here. Keep `remix_author` and `remix_version`
for credit. Your fork uses local goals and is for practice only.
Our practice crowd reacts to your music. FILAMENT’s official crowd on the site is stricter and different.
Start with a new sign and matching lights. Keep the club’s custom `build(ctx)`
and `ctx.kit.world`. The palette lists options for new details.

| File | What to edit |
| --- | --- |
| `room/NAME.ts` | Set dancer count in `const people`. Edit the signs, painted FILAMENT text and `PAIRS` light colours. Keep the deck, sound and crowd hooks. Use browser JavaScript. |
| `room/NAME-crowd.ts` | How each dancer moves and is drawn. Keep the energy input. |
| `room/dj-club.hdr` | Lighting and reflections. The fork keeps this filename. |
| `physics.json` | Edit original bodies by hand. Export new kit bodies with `pai env check . --write-physics`. |
| `scene.json` | Named visitors, starting spots, floor, clock and sensor settings under `place`. |
| `challenge.json` | The crate, the night's steps, requests and local goals. |
| `starter/facts.json` | A sample of the live facts. Keep it in sync with the crate. |
| `starter/main.py` | The first DJ program. It reads the live crate on the opening cue. |
| `examples/good.py` and `examples/weak.py` | Programs that show the difference the goals measure. |
| `NOTES.md` | Tips copied into the player's `PROBLEM.md`. Update obsolete instructions after a remix. |
| `picture.jpg` | Run `pai env check . --write-picture` in this folder to replace it. |
| `AGENTS.md` and `CLAUDE.md` | These instructions and the pointer Claude Code reads. |

**Check a fork.** Run `pai env check . --speed 4 --require-render --require-score`
in this source folder for a quick pass. The two examples each play 202 seconds.
Allow about seven minutes at the default speed of 1, plus browser startup.
Recheck timing at speed 1 before sharing.

The JPEG dimensions printed by a normal check describe the existing cover.
To save a new opening view, run `pai env check . --write-picture --speed 4`.
Chrome replaces `./picture.jpg` here (`environments/NAME/picture.jpg` in
the bundle). This command also runs both examples.

**Thin the crowd.** In `room/NAME.ts` keep eight entries in `const people`
for eight dancers instead of 18. Each entry holds X, Z, model, shirt, skin,
hair and optional height scale. Keep dancers on both sides of the booth.
Lower graphics settings show only the first 14 or eight. Keep the named
visitors in `scene.json` so requests still work.

**Slow the set.** BPM sets the beat. The dancers follow `crowd/energy.level`
for intensity. Every three seconds the practice crowd responds to recent
track `energy` values, tempo, transitions and requests. Lowering BPM alone
can leave a lively dance floor. For a relaxed set, lower the energy curves
too and listen for requests. Silence cools the floor.

**Set the scene.** In `scene.json`, `place.time` starts at `"23:00"` unless
the practice sets its own `time`. `place.air` starts at 1400 ppm CO₂, 26 °C
and 55% humidity in 330 m³. Update `place.room.size` (width, height, depth)
and colours to describe the build. `place.light.luma` starts at 40 for
`eyes/light`. Change visible walls and stage lights in `room/NAME.ts`.
For reflections, use a 2:1 equirectangular Radiance HDR image (RGBE, 128 × 64
in FILAMENT). The room loads `room/dj-club.hdr` at `/mirror/rooms/dj-club.hdr`.
If you rename the file, change `environment.url` in the room code too.

**Add a seat or sky.** Inside `build(ctx)`, insert kit calls just before
`const extra = ctx.kit.finish(club)`. The builder attaches them automatically.

```js
ctx.kit.sofa({id:"terrace-seat", position:[1.7,-1.15,-2]})
ctx.kit.sky({top:"#524785", horizon:"#ffb47e", down:1.43})
```

Choose a clear spot for the sofa. For an outdoor view, remove any roof,
wall or opaque `skyline` panel blocking the dome. `down` is the camera
angle in radians from vertical. After adding, moving or removing kit solids,
run `pai env check . --write-physics --speed 4`. This updates kit bodies
and preserves hand-written bodies. Match any original solids you moved
or removed by editing `physics.json` yourself.

**Move a prop.** The booth and decks are fixed solids. Loose bodies have
mass in kg. Unlike kit parts, `physics.json` positions are body centres in
metres, Y up. A 0.115 m cup standing on the booth has centre Y = 0.0575.
Keep body IDs, mesh names and pivots aligned. Check contact after moving it.

**Change a request.** Find Mel's `say` step and ask for “Neon Tide” instead
of “Low Sun”. Keep the booth caption and walk timed to her arrival. Match
the title exactly in `facts.crate`. Keep any practice-specific `facts` in
sync because those override the shared facts. `facts.table` describes
messages. Use unique record titles, artist, bpm, `length_s` of 30, drop
times in `drops_at_s` and 30 `energy` values from 0 to 9. Look up energy by
title in `sim/facts`. Live `music/now` omits it.

**Make it count.** The original six local goals check one cue each.
Send `music/play` before each cue starts at 5, 35, 65, 95, 125 and 155 seconds.
Each track lasts 30 seconds. A command at the start of a cue is too late.
For Mel's request near 46 s, let the good DJ queue her track for cue 3
before 65 s with `pai.publish("music/play", {"cue": 3, "title": "Neon Tide"}, latest=True)`.
Use the title the DJ heard. Keep that choice when the reminder arrives at
55 seconds. A later command for cue 3 replaces the earlier one. An extra goal can check the command in the response window.

```json
{"say":"Queue Mel's request","topic":"music/play","is":{"cue":3,"title":"Neon Tide"},"from":49,"to":64}
```

Confirm in the run that the track actually played. A queued command alone
doesn't prove that. Keep the club's timing intact when changing the look."""


_PEOPLE = """## Set the scene

In `scene.json` keep `scene` at 1, `name` equal to the folder ID and `title`
human-readable. Leave `moments` empty. The loader takes practice from
`challenge.json`. Inside `place` use these fields.

- `spots` maps names to [X, Z, heading in degrees from +Z toward +X].
  Keep `away` for offstage. People there are hidden until they walk in.
- `people` holds up to 12 visitors. Give each a unique lowercase `id`,
  `name` and starting spot `at`. Set `role`, `pose`, `appearance` and `colour`
  for the character. For example, `{"id":"maya","name":"Maya","at":"visitor","pose":"stand"}`.
- `floor` is ground Y in metres. Match `room.size` and the `wall`, `floor`
  and `accent` colours in `room` to the build. `desk` describes the desk
  style (e.g. `"round"`). `props` lists details like `{"kind":"book","count":2}`
  (up to 200 entries, 1–40 each). Build physical objects in the room too.
- `light.luma` (0–255) sets ambient brightness for `eyes/light`. Adjust
  visible lighting separately in the room code.
- `sound.floor_db` (−100 to 0) sets background level. `sound.classes` maps
  sound names to scores for `ears/classes`. Start quiet with `{}`.
- `air` sets `room_m3` (1–10000), `co2_ppm` (0–10000), `temperature` and
  `humidity` for the room simulation. `time` is local HH:MM, e.g. `"21:30"`.

## Write a practice

In `challenge.json` set `room` to the folder ID. Put shared data under
top-level `facts`. A practice's own `facts` replaces the entire shared object.
Keep `starter/facts.json` as a sample. Read `pai.latest("sim/facts")` at
the opening cue for the actual run.

Give each entry in `practice` a unique `name`, a `title`, a `problem`,
a duration `lasts` in seconds, `steps` and `goals`. Declare custom inputs
in `topics`. Use `start` to override a visitor's starting spot or pose.
Subscribe before waiting for a cue in `starter/main.py`. Have `examples/good.py`
respond to that cue and `examples/weak.py` miss a meaningful goal. Each runs
independently.

{night_desk}### Step examples

Copy individual objects into `steps`. Replace `maya`, `entrance` and `visitor`
with IDs in your scene. Order by `at` in seconds from the start of practice.
Timed actions use `takes` in seconds (default 1, minimum 0.1). Poses last
until changed. Add `stand` to reset a pose. Any step can set `caption`.

| Person action | Example |
| --- | --- |
| Walk between spots, then stand. Omit `from` to start here. | `{"at":0,"do":"walk","who":"maya","from":"entrance","to":"visitor","takes":2}` |
| Sit at the current spot. | `{"at":2,"do":"sit","who":"maya"}` |
| Return to standing. | `{"at":2,"do":"stand","who":"maya"}` |
| Hide immediately and cancel walking. | `{"at":2,"do":"leave","who":"maya"}` |
| Speak within 3 m of the robot. | `{"at":2,"do":"say","who":"maya","text":"Hello!","takes":1.5}` |
| Turn the gaze toward a target. | `{"at":2,"do":"look","who":"maya","to":"lamp"}` |
| Type while looking at the screen. | `{"at":2,"do":"type","who":"maya"}` |
| Stretch in place. | `{"at":2,"do":"stretch","who":"maya"}` |
| Lean toward the desk. | `{"at":2,"do":"lean","who":"maya"}` |
| Wave a greeting. | `{"at":2,"do":"wave","who":"maya"}` |
| Nod in agreement. | `{"at":2,"do":"nod","who":"maya"}` |
| Make a sudden clap sound. | `{"at":2,"do":"clap","who":"maya"}` |
| Make a knock sound at the visitor. | `{"at":2,"do":"knock","who":"maya"}` |
| Trigger a pet touch on the robot. | `{"at":2,"do":"pat","who":"maya"}` |
| Set `body/hand.pushed` for the duration. Props stay independent. | `{"at":2,"do":"push","who":"maya","takes":1}` |
| Take a drinking pose. | `{"at":2,"do":"drink","who":"maya"}` |
| Show a tired yawn. | `{"at":2,"do":"yawn","who":"maya"}` |
| Make a laughter sound. | `{"at":2,"do":"laugh","who":"maya"}` |
| Dance at the current spot. | `{"at":2,"do":"dance","who":"maya"}` |
| Raise a toast. | `{"at":2,"do":"toast","who":"maya"}` |
| Lower into a squat. | `{"at":2,"do":"squat","who":"maya"}` |
| Hold a plank pose. | `{"at":2,"do":"plank","who":"maya"}` |
| Take a reading pose. | `{"at":2,"do":"read","who":"maya"}` |
| Take a writing pose. | `{"at":2,"do":"write","who":"maya"}` |

`voice/heard` has no speaker ID. Group partial text by `request`. A new
line can interrupt a speaker before `finished` becomes true.

| Room step | Example |
| --- | --- |
| Simulate a sound for the microphone sensors. | `{"at":1,"do":"sound","kind":"knock","db":-20,"takes":1}` |
| Send an input on a declared topic. Avoid reserved `sim/` names. | `{"at":1,"do":"event","topic":"desk/bell","message":{"pressed":true}}` |
| Change the CO₂ reading. | `{"at":1,"do":"air","co2_ppm":900}` |
| Set a door state and make a door sound. | `{"at":1,"do":"door","name":"front","value":"open"}` |
| Set a named screen state. | `{"at":1,"do":"screen","name":"menu","value":"on"}` |
| Advance time of day by seconds and set its rate (0.01–300). Step times stay fixed. | `{"at":1,"do":"clock","advance":60,"rate":2}` |
| Label the shot in `sim/stage` and set its caption. | `{"at":1,"do":"shot","shot":"hero","caption":"A visitor arrives"}` |
| Match a retained message. Supply both branches with absolute times at or after the decision. | `{"at":2,"do":"if","topic":"light/drawn","is":{"colour":"cyan"},"then":[{"at":3,"do":"wave","who":"maya"}],"else":[]}` |

### Score observable responses

Keep the speech goal for either robot. The cyan and vase examples below
are lamp-only. Skip the light condition above for Reachy Mini. The light example matches
`pai.light("cyan", 3)`. For a bump, use the IDs and order seen in `world/contact`.

```json
[
  {"say":"Say welcome once","topic":"voice/said","words":["welcome"],"from":4,"to":8,"count":[1,1]},
  {"say":"Show cyan","topic":"light/drawn","is":{"colour":"cyan","level":3}},
  {"say":"Nudge the vase","topic":"world/contact","is":{"a":"lamp","b":"vase","event":"hit"}}
]
```

- `is` matches all listed top-level fields on one message. Extra fields
  are fine. A list of values for one field accepts any of them.
- `words` accepts any listed whole word in `text`, ignoring case.
  Use `mentions` for substrings.
- `count:[low,high]` counts matching messages in the `from`–`to` window,
  including both bounds. Defaults are the whole practice and at least one
  match. Two greetings in one message count once. Two matching draws count
  twice. Use `[0,0]` to forbid a match. For `body/gesture` only non-idle
  starts count. Scripted inputs never earn credit."""


_NIGHT_DESK = """At the night desk, Maya starts in view at `visitor`. The practice
uses `start` to move her to the entrance before she walks up.

This example gives the robot four seconds to greet Maya after the bell.

```json
{
  "name":"welcome", "title":"First guest", "problem":"Welcome Maya when the bell rings.",
  "lasts":8, "start":{"maya":{"at":"entrance"}}, "topics":["desk/bell"],
  "steps":[
    {"at":0,"do":"walk","who":"maya","from":"entrance","to":"visitor","takes":1.8},
    {"at":2,"do":"say","who":"maya","to":"lamp","text":"Hi, is this the night desk?","takes":1.6},
    {"at":4,"do":"event","topic":"desk/bell","message":{"pressed":true}},
    {"at":6,"do":"wave","who":"maya","takes":1}
  ],
  "goals":[{"say":"Welcome Maya once after the ring","from":4,"to":8,"topic":"voice/said","words":["welcome"],"count":[1,1]}]
}
```

"""
