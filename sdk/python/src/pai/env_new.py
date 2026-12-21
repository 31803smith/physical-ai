"""Create a small playable environment without downloading a reference."""
from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from . import environments, env_room
from .sim_files import valid_id

ROOM = """// Browser JavaScript. Metres, +Y up, +Z toward the open front.
export function build({ kit }) {
  kit.room({
    floor: { width: 6, depth: 4, y: -0.75, color: '#ae7651' },
    walls: { height: 3, color: '#37505a' },
    light: { color: '#ffeed4', intensity: 1.55 },
  })
  kit.counter({ position: [0, -0.75, 0], size: [2.6, 0.75, 1.2], color: '#164644', top: '#ac6f48' })
  kit.lampSpot({ position: [-0.42, 0, -0.1] })
  // A 150 g tumbler inside the lamp's reach. The body pivots at its centre.
  kit.cylinder({ id: 'cup', position: [-0.56, 0, -0.16],
    size: [0.082, 0.115, 0.082], mass: 0.15, color: '#c65a30' })
  kit.bell({ position: [0.08, 0, 0.1], topic: 'desk/bell' })
  kit.box({ id: 'ledger', position: [0.45, 0, -0.08], size: [0.24, 0.025, 0.31], color: '#784438' })
  kit.box({ position: [0.45, 0.025, -0.08], size: [0.22, 0.003, 0.29],
    color: '#ffebbe', collision: 'none' })
  // Ruled guest book with a ribbon and brass pen.
  const detail = (position, size, color) => kit.box({ position, size, color, collision: 'none' })
  for (let line = 0; line < 9; line++) {
    detail([0.45, 0.028, -0.18 + line * 0.025], [0.17, 0.002, 0.003], '#a28671')
  }
  detail([0.39, 0.03, -0.085], [0.009, 0.002, 0.3], '#963723')
  detail([0.535, 0.03, -0.11], [0.012, 0.012, 0.15], '#b67b33')
  kit.sign({ id: 'welcome', position: [-0.86, 0, 0.22], size: [0.33, 0.105, 0.04], text: 'Welcome' })

  // Light the entrance and leave the middle clear for Maya.
  kit.sign({ position: [-0.90, 0.47, -1.96], text: 'NIGHT DESK', color: '#173338', ink: '#ffda93' })
  kit.window({ position: [0.99, 0.03, -1.94], panes: 4 })
  kit.pendant({ position: [-1.17, 1.20, -0.65], power: 3.6, color: '#b06e38' })
  kit.plant({ position: [0.67, -0.75, -1.51], color: '#bf7742' })
  detail([0, -0.75, -1.96], [6, 0.78, 0.05], '#173338')
  detail([0, 0.03, -1.95], [6, 0.022, 0.055], '#cb9453')
  for (let i = 0; i < 12; i++) {
    detail([-2.95 + 0.085 * i, 0.05, -1.96], [0.047, 2.2, 0.06], '#805239')
  }
  return kit.finish({ view: { back: 2.23, up: 0.18, overview: { x: -0.42, z: -0.22, azimuth: -0.17 } } })
}
"""


PROGRAM = '''import pai

with pai.connect(), pai.listen("desk/bell") as rings:
    for ring in rings:
        if ring.get("pressed"):
            pai.say("Welcome!")
'''


def register(subparsers):
    env_room.register(subparsers)
    registration = subparsers.add_parser("import", help="register a trusted copy of a local environment",
        description="Register a source folder in place. Opening it loads its JavaScript. "
                    "Check runs Python examples with your permissions. Inspect both before trusting a copy.")
    registration.add_argument("folder", type=Path)
    registration.add_argument("--trust", action="store_true", help="trust this folder's code and future edits")
    registration.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    registration.set_defaults(run=register_copy)
    cmd = subparsers.add_parser("new", help="create an environment source folder",
                                 description="Run pai env new my-place to create environments/my-place/. To fork (remix) FILAMENT, run pai env new my-club --from dj-club.")
    cmd.add_argument("name", help="new environment ID, such as my-place")
    cmd.add_argument("--from", dest="source", help="fork (remix) dj-club or one of your local environments")
    cmd.add_argument("--kind", default="lamp", help="robot kind (default: lamp)")
    cmd.add_argument("--author", default="Local author", help="name to credit (default: Local author)")
    cmd.add_argument("--directory", type=Path, help="parent folder (default: environments/)")
    cmd.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print the created source folder as JSON")
    cmd.set_defaults(run=run)


def _card(path):
    from . import testing
    pages = testing.mirror_pages()
    if pages and (pages / "creator-desk.jpg").is_file():
        shutil.copyfile(pages / "creator-desk.jpg", path)
        return
    # A source checkout can create a folder before the packaging render.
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
    task = "Maya arrives at the night desk. Say welcome when she rings the bell."
    info = dict(name=name, title=title, teaser=task, version="1.0.0", author=author, robot=robot, robots=[robot], scored_by="goals")
    if robot in environments.SIMULATED:
        info["physics"] = "mujoco"
    place = dict(spots={"away": [2.5, -0.90, 270], "entrance": [1.75, -0.96, 270], "visitor": [-0.15, -1.02, 6]},
                 people=[dict(id="maya", name="Maya", at="visitor", pose="stand", role="guest", appearance="kim", colour="#c07842")],
                 props=[], desk="round", floor=-0.75,
                 room=dict(size=[6, 3, 4], wall="#37505a", floor="#ac6f48", accent="#ffce65"),
                 light=dict(luma=35), sound=dict(floor_db=-45, classes={}),
                 air=dict(room_m3=72, co2_ppm=550, temperature=22, humidity=45))
    scene = dict(scene=1, name=name, title=title, place=place, moments=[])
    moment = dict(name="welcome", title="Welcome a guest", problem=task, lasts=8,
                  start={"maya": {"at": "entrance"}},
                  topics=["desk/bell"], picture="picture.jpg",
                  steps=[dict(at=0, do="walk", who="maya", to="visitor", takes=1.8, **{"from": "entrance"}),
                         dict(at=2, do="say", who="maya", text="Hi, is this the night desk?", to="lamp", takes=1.6),
                         dict(at=4, do="event", topic="desk/bell", message={"pressed": True}),
                         dict(at=6, do="wave", who="maya", takes=1)],
                  goals=[dict({"from": 4}, say="Welcome the guest", topic="voice/said", words=["welcome"])])
    job = dict(id=name, room=name, title=title, starter="starter/", facts={}, practice=[moment])
    for sub in ("examples", "starter", "room"):
        (folder / sub).mkdir()
    for key, value in (("environment", info), ("scene", scene), ("challenge", job), ("starter/facts", {})):
        (folder / f"{key}.json").write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (folder / "room" / f"{name}.ts").write_text(ROOM, encoding="utf-8")
    for path, line in (("starter/main", "Hello!"), ("examples/weak", "Hello!"), ("examples/good", "Welcome!")):
        (folder / f"{path}.py").write_text(PROGRAM.replace("Welcome!", line), encoding="utf-8")
    if robot in environments.SIMULATED:
        (folder / "physics.json").write_text(json.dumps(env_room.starter_world(), indent=2) + "\n", encoding="utf-8")
    _card(folder / "picture.jpg")


def bundled(name):
    from . import testing
    pages = testing.mirror_pages()
    if not pages or not (pages / "room-sources.json").is_file():
        raise ValueError("Install the creator SDK with its bundled viewer.")
    return any(key.startswith(name + "/room/") for key in environments.read(pages / "room-sources.json"))


def register_copy(args):
    from . import env_check
    if args.target or not args.trust:
        raise ValueError("Inspect the room JavaScript and Python examples first. "
                         "Use pai env import <source-folder> --trust only for a trusted local folder.")
    if args.folder.is_symlink() or not args.folder.is_dir():
        raise ValueError("Choose a real environment source directory.")
    folder = args.folder.resolve()
    name = folder.name
    if not valid_id(name) or name in {"dj-club", "this-computer"} or bundled(name):
        raise ValueError("Choose a local environment with its own name. Bundled rooms cannot be replaced.")
    entry = environments.catalog()["entries"].get(name)
    existing = environments.created(name)
    if ((existing is not None and existing != folder) or
            (entry is not None and ("folder" not in entry or entry["folder"].resolve() != folder))):
        raise ValueError(f"{name} already belongs to another environment. Keep its registration or choose another name.")
    # Static validation only. Registration must not start Chrome or run the examples.
    try:
        env_check._validate(folder)
        environments.remember(folder)
    except (OSError, SyntaxError, KeyError, TypeError) as error:
        raise ValueError(f"Cannot register {folder}: {error}") from error
    print(json.dumps(dict(name=name, folder=str(folder))) if args.json else
          f"Registered {folder} in place. Run pai env open {name} from your working directory.")
    return 0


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
            if args.source:
                from .env_remix import copy_public
                copy_public(args.source, folder)
            from .env_author_guide import guide
            club = environments.read(folder / "environment.json").get("music") == "club"
            instructions = guide(args.name, args.source, club=club, kind=args.kind)
            (folder / "AGENTS.md").write_text(instructions, encoding="utf-8")
            (folder / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
            folder.rename(target)
        environments.remember(target)
    except ImportError as exc:
        raise ValueError("Install Pillow to draw the environment card.") from exc
    except OSError as exc:
        raise ValueError(f"Cannot create {target}: {exc}") from exc
    hint = (f"Run pai env open {args.name} to see changes.\nRun pai env check {target}"
            if args.kind in environments.SIMULATED else f"This SDK cannot simulate {args.kind} yet.")
    print(json.dumps({"folder": str(target)}) if args.json else
          f"Created {target}. See {target}/AGENTS.md. Edit {target}/room/{args.name}.ts.\n{hint}")
    return 0
