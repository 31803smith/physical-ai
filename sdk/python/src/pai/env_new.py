"""Create a small playable environment without downloading a reference."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from . import environments
from .sim_files import PEOPLE, ROOM as ROOM_STEPS, valid_id

ROOM = """// Save edits to refresh the open viewer. See AGENTS.md for the room kit.
// Keep this .ts file valid JavaScript. Mirror provides Three.js in ctx.THREE.
export async function build(ctx) {
  const T = ctx.THREE ?? await import('three');
  const root = new T.Group();
  const sky = '#cce4e9';
  const wood = 0xb77d56;
  const brass = 0xffb52e;

  function mesh(shape, color, x, y, z) {
    const part = new T.Mesh(shape, new T.MeshStandardMaterial({ color }));
    part.position.set(x, y, z);
    part.castShadow = part.receiveShadow = true;
    root.add(part);
    return part;
  }

  // The robot stands on the counter at y = 0. All distances are in metres.
  mesh(new T.BoxGeometry(2.6, 0.08, 1.2), wood, 0, -0.04, 0);
  mesh(new T.CylinderGeometry(0.1, 0.11, 0.025, 32), 0x263a52, 0.08, 0.013, 0.1);
  mesh(new T.SphereGeometry(0.09, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2), brass, 0.08, 0.025, 0.1);
  const button = mesh(new T.CylinderGeometry(0.018, 0.012, 0.025, 24), 0x263a52, 0.08, 0.123, 0.1);
  root.add(new T.HemisphereLight(0xfff4df, 0x768da7, 2));
  let press = 0;
  return {
    root, sky, view: { back: 1.3, up: 0.1 },
    topics: ['desk/bell'],
    onTopic(topic, message) {
      if (topic === 'desk/bell' && message.pressed) press = 0.3;
    },
    update(t, dt) {
      press = Math.max(0, press - dt);
      button.position.y = 0.123 - 0.015 * Math.sin(Math.PI * press / 0.3);
    },
    dispose() {
      root.traverse(part => {
        if (!part.isMesh) return;
        part.geometry.dispose();
        part.material.dispose();
      });
    },
  };
}
"""

GUIDE = """# Build NAME with your agent

Treat the person's description as a complete request for a playable environment.
Choose reasonable details. Build the room, place people, write the practice,
and update the starter, both examples, facts and card together. Show what
the robot actually does. For a working demo, make starter/main.py perform
the requested behaviour. For a learning exercise, leave a clear task in the
starter and put the complete solution in examples/good.py.
Work only in this source folder and a fresh local
working copy. Use the installed pai command. No SDK checkout or Node needed.

## Build, check and see it

1. Read this folder's files. Keep NAME as the ID throughout. Start with the
   interaction the person wants and choose observable inputs and responses.
2. Run `pai env check . --require-score` here. This runs both Python examples
   with your permissions. Only use trusted code. Fix every failed comparison.
   Check validates the exported builder name but does not render JavaScript.
3. Leave the source folder. In a fresh empty directory outside it, run
   `pai env open NAME` by name. Keep browser profiles, temporary files and
   virtual environments outside the source too. Check rejects symlinks even
   in subfolders. The SDK remembers this source folder. For automation use `--no-open --json` and
   visit the returned viewer URL in a WebGL browser. Inspect the 3D canvas
   after the loading card disappears. Check that the robot and guests are
   visible, with no error message. A card or successful HTTP request alone
   does not prove the room rendered.
4. In that directory's new NAME/ working copy run `pai env test`. It runs
   main.py copied from starter/main.py on first open. Reopening preserves it.
   To see the best behaviour, copy examples/good.py from here to main.py
   in a **fresh disposable copy** and run the test there. Never replace a
   developer's changes. Inspect runs/last.json for what happened.
5. Saving room/NAME.ts, scene.json or challenge.json updates the viewer
   after any active practice. Reopen for new art or an updated problem sheet.
   Stop a temporary simulator you started with `pai sim stop`. Report the
   scores, what you saw, and any unverified part.

## Verify the view and make the card

When automating Mirror, wait for `canvas[data-place="NAME"]` and for
`.pg-room-loading` to disappear. Check data-people on that canvas for
the guest IDs. Read any alert and browser errors, fix the builder and save.
A valid export can still fail inside build(), for example with bad geometry.
If a head is cropped, increase view.back and view.up in small steps, for
example to {back: 1.8, up: 0.2}. For a matching card, close the
panes, wait for people to settle, then save a 960×540 JPEG of the rendered
scene as picture.jpg. Check again after replacing the card.

## Draw the room

Keep the .ts module valid browser JavaScript. Mirror supplies Three.js as
`ctx.THREE`. In `build(ctx)`, change sky, wood or brass first. The mesh helper
takes geometry, colour and x, y, z in metres. X goes right, Y up, Z toward the
viewer. Leave room for the robot at (-0.42, 0, -0.1) on the surface at y = 0.
For a planter and a ball of leaves, add these calls before the return.

```js
mesh(new T.CylinderGeometry(0.08, 0.06, 0.14, 24), 0xbf6240, 0.55, 0.07, -0.2)
mesh(new T.SphereGeometry(0.1, 24, 16), 0x497b54, 0.55, 0.21, -0.2)
```

Use BoxGeometry for walls and shelves, Group for related parts, PointLight
for a bulb and HemisphereLight for soft fill. For a model in room/ use
`root.add((await ctx.loader.loadAsync('/mirror/rooms/porch.glb')).scene)`.
Return root, sky and dispose(). Release added geometries, textures and
materials on disposal. Optional return fields include `view: {back: 1.3, up: 0.1}`,
`update(t, dt)` in seconds, `topics: ['desk/bell']` and `onTopic(topic, message)`
for a visual response. Geometry alone does not send sensor messages.

## Place people in scene.json

Keep scene 1, the folder name, place and moments. The template includes
an offstage away spot and `"visitor": [-0.50, -0.90, 6]` in spots. Each triple gives x, z in
metres and heading in degrees from +Z toward +X. Here is the template guest.

```json
[{"id":"maya","name":"Maya","at":"visitor","pose":"stand","role":"guest"}]
```

Keep IDs unique and lowercase with hyphens. Use at "away" for someone off
stage. Set place.floor to the height of their feet. Light luma, sound floor_db
and air co2_ppm set sensor conditions. Draw visible scenery in the module.

## Script a practice in challenge.json

Keep room equal to the folder name. Each practice entry needs a unique name,
title, problem, lasts in seconds, steps and goals. Declare custom topics like
desk/bell in topics. Set start to `{"maya":{"at":"away"}}` for this entrance.
Use these steps in time order within a five-second practice.

```json
[
  {"at":0,"do":"walk","who":"maya","to":"visitor","takes":1.5},
  {"at":1.6,"do":"event","topic":"desk/bell","message":{"pressed":true}},
  {"at":3,"do":"wave","who":"maya","takes":1}
]
```

People actions take who. Use say with text, walk with to and optional from.
Available actions are PEOPLE_ACTIONS.
Room steps are ROOM_ACTIONS. Sound takes kind and db, air takes co2_ppm,
clock takes rate, and if takes topic, is and two step arrays then and else
with absolute times. Never script sim/ topics. Add variants as shallow
overrides of the practice entry. Each base comes before its variants in
`pai env test --variation 0` order. Keep facts and starter/facts.json useful.

## Listen and respond

A step like `{"at":2,"do":"say","who":"maya","text":"Is it open?","takes":1.5}`
delivers partial transcripts, then a final voice/heard message at 3.5 seconds
if Maya is on stage within three metres of the robot. Wait for finished.
Use an event for a device signal. To handle both, subscribe before blocking
and process messages in order. This pattern needs both topics in the practice.

```python
import queue
import pai

inbox = queue.Queue()
with (
    pai.connect(),
    pai.subscribe("voice/heard", lambda m: inbox.put(("speech", m))),
    pai.subscribe("desk/bell", lambda m: inbox.put(("bell", m))),
):
    while True:
        kind, msg = inbox.get()
        if kind == "speech" and msg.get("finished"):
            print(msg["text"], flush=True)
        elif kind == "bell" and msg.get("pressed"):
            pai.say("Welcome!")
```

Use the input values to decide what to say. Track pending requests, clear
them after responding and test a different request or an unrelated signal.
Use simulator events for timing. Wall-clock sleeps drift at different speeds.
Each example runs alone as main.py with facts.json in a temporary directory.

## Check the robot's response

For the steps above use this goals array. The label in say explains a pass.

```json
[{"say":"Welcome Maya once","from":1.6,"to":5,"topic":"voice/said","words":["welcome","greetings"],"count":[1,1]}]
```

Goals observe robot outputs. Injected room events cannot earn credit.
Set from and to around the response, after the final input. Provide a separate
goal for each required fact. words accepts ANY listed word ignoring case.
Use mentions for a substring. To forbid a premature announcement, match
the unwanted words with zero allowed occurrences. For example, if the
signal is at second 4, use this goal.

```json
{"say":"Wait for the signal","topic":"voice/said","words":["ready"],"count":[0,0],"from":0,"to":3.99}
```

Each goal needs say and one of topic, never or same. To require a positive
reply that also avoids a word, add `"not_says":["ready"]` to a voice/said
goal with the desired words. That field alone is not a complete goal.
Use is for matching message fields, count for an inclusive range and never
for forbidden topics, for example `{"say":"Stay quiet before the ring","never":["voice/said"],"to":1.6}`.
Update examples/good.py to respond correctly and examples/weak.py to miss a
goal. The good example must beat the weak one on every variation.
Keep the title and teaser in environment.json and picture.jpg
consistent with the experience.
"""

PROGRAM = '''import pai

with pai.connect(), pai.listen("desk/bell") as rings:
    for ring in rings:
        if ring.get("pressed"):
            pai.say("Welcome!")
'''


def register(subparsers):
    cmd = subparsers.add_parser("new", help="create a playable environment folder")
    cmd.add_argument("name", help="lowercase words separated by hyphens")
    cmd.add_argument("--kind", default="lamp", help="robot kind (default: lamp)")
    cmd.add_argument("--author", default="Local author")
    cmd.add_argument("--directory", type=Path, help="parent folder (default: environments/)")
    cmd.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    cmd.set_defaults(run=run)


def _card(path):
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (960, 540), "#cce4e9")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 355, 960, 540), fill="#b77d56")
    draw.ellipse((259, 369, 755, 442), fill="#975e42")
    draw.rounded_rectangle((416, 120, 544, 250), 22, fill="#263a52")
    draw.ellipse((429, 85, 531, 140), fill="#ffe598")
    draw.pieslice((298, 180, 662, 518), 180, 360, fill="#e49b2d")
    draw.pieslice((316, 180, 605, 518), 180, 360, fill="#ffce65")
    draw.arc((348, 204, 603, 507), 200, 255, fill="#fff0b3", width=16)
    draw.rounded_rectangle((266, 340, 694, 402), 22, fill="#263a52")
    draw.rounded_rectangle((284, 354, 676, 364), 5, fill="#526880")
    for x in (270, 690):
        side = -1 if x < 480 else 1
        for y in (161, 229):
            draw.line((x, y, x + 54 * side, y + (y - 210)), fill="#263a52", width=13)
    image.save(path, quality=92)


def _write(folder, name, author, robot="lamp"):
    title = name.replace("-", " ").title()
    task = "Say welcome when someone rings the desk bell."
    info = dict(name=name, title=title, teaser=task, version="1.0.0", author=author, robot=robot, scored_by="goals")
    place = dict(spots={"away": [2.5, -0.90, 270], "visitor": [-0.50, -0.90, 6]},
                 people=[dict(id="maya", name="Maya", at="visitor", pose="stand", role="guest")],
                 props=[], desk="round", floor=-0.75,
                 room=dict(size=[5, 3, 4], wall="#cce4e9", floor="#b77d56", accent="#ffce65"),
                 light=dict(luma=110), sound=dict(floor_db=-45, classes={}),
                 air=dict(room_m3=60, co2_ppm=550, temperature=22, humidity=45))
    scene = dict(scene=1, name=name, title=title, place=place, moments=[])
    moment = dict(name="welcome", title="Welcome a guest", problem=task, lasts=5,
                  topics=["desk/bell"], picture="picture.jpg",
                  steps=[dict(at=1, do="event", topic="desk/bell", message={"pressed": True}),
                         dict(at=3, do="wave", who="maya", takes=1)],
                  goals=[dict({"from": 1}, say="Welcome the guest", topic="voice/said", words=["welcome"])])
    job = dict(id=name, room=name, title=title, starter="starter/", facts={}, practice=[moment])
    for sub in ("examples", "starter", "room"):
        (folder / sub).mkdir()
    for key, value in (("environment", info), ("scene", scene), ("challenge", job), ("starter/facts", {})):
        (folder / f"{key}.json").write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (folder / "room" / f"{name}.ts").write_text(ROOM, encoding="utf-8")
    for path, line in (("starter/main", "Hello!"), ("examples/weak", "Hello!"), ("examples/good", "Welcome!")):
        (folder / f"{path}.py").write_text(PROGRAM.replace("Welcome!", line), encoding="utf-8")
    guide = GUIDE.replace("NAME", name).replace("PEOPLE_ACTIONS", ", ".join(sorted(PEOPLE)))
    (folder / "AGENTS.md").write_text(guide.replace("ROOM_ACTIONS", ", ".join(sorted(ROOM_STEPS))), encoding="utf-8")
    _card(folder / "picture.jpg")


def run(args):
    if args.target or not valid_id(args.name) or not args.author.strip():
        raise ValueError("Use a local name like desk-bell and a nonempty author.")
    if not valid_id(args.kind):
        raise ValueError("Use a robot kind such as lamp or reachy-mini.")
    parent = args.directory or Path("environments")
    target = parent / args.name
    if os.path.lexists(target):
        raise ValueError(f"{target} already exists. Choose another name.")
    if args.name == "this-computer" or args.name in environments.catalog()["entries"]:
        raise ValueError(f"{args.name} is already in the catalog. Choose another name.")
    try:
        parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=parent) as temp:
            folder = Path(temp) / args.name
            folder.mkdir()
            _write(folder, args.name, args.author, args.kind)
            folder.rename(target)
        environments.remember(target)
    except ImportError as exc:
        raise ValueError("Install Pillow to draw the environment card.") from exc
    except OSError as exc:
        raise ValueError(f"Cannot create {target}: {exc}") from exc
    hint = (f"Run pai env open {args.name} to see changes.\nRun pai env check {target}"
            if args.kind == "lamp" else f"This SDK cannot simulate {args.kind} yet.")
    print(json.dumps({"folder": str(target)}) if args.json else
          f"Created {target}. See {target}/AGENTS.md. Edit {target}/room/{args.name}.ts.\n{hint}")
    return 0


def bundled(name):
    from . import testing
    pages = testing.mirror_pages()
    if not pages or not (pages / "room-sources.json").is_file():
        raise ValueError("Install the creator SDK with its bundled viewer.")
    return any(key.startswith(name + "/room/") for key in environments.read(pages / "room-sources.json"))
