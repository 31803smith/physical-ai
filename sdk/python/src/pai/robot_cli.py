"""Named robot commands and the shared resolver for the CLI."""

from __future__ import annotations

from contextlib import ExitStack
import json
import os
import sys
from typing import NamedTuple

from . import client, robots, sim_background


class Robot(NamedTuple):
    name: str
    model: str
    address: str


def initialize(player):
    """Install the named robot's body before the simulator announces its address."""
    if player is not None and os.getenv("PAI_ROBOT_MODEL") == "reachy-mini":
        player.scene(dict(player.file, robot_kind="reachy-mini"))


def _scope(item):
    if "id" in item:
        os.environ["PAI_ROBOT_ID"] = item["id"]
        os.environ["PAI_ROBOT_MODEL"] = item["model"]
    else:
        os.environ.pop("PAI_ROBOT_ID", None)
        os.environ.pop("PAI_ROBOT_MODEL", None)


def _lookup(db, name):
    if name is None:
        name = db["current"]
    if name not in db["robots"]:
        raise ValueError(f"No robot named {name}. Run pai robot ls to see your robots.")
    return name, db["robots"][name]


def is_virtual(name=None):
    with robots.registry() as db:
        return "id" in _lookup(db, name)[1]


def _resolve(name, item, start=False):
    _scope(item)
    model = item["model"]
    if "host" in item:
        return Robot(name, model, item["host"])
    address = robots.simulator()
    if start and not address:
        if model == "reachy-mini":
            from . import reachy_body
            reachy_body.model_path(fetch=True)
        viewer = sim_background.folder().resolve() / "environment-viewer"
        index = viewer / "index.html"
        if viewer.is_symlink() or index.is_symlink():
            raise ValueError("Use a viewer directory and index.html without symbolic links.")
        viewer.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not index.exists():
            index.touch()
        said, started = sim_background.start(["--mirror", str(viewer), "--port", "0"])
        address = said["robot"]
        if started:
            print(f"Started virtual robot {name} ({model}).", file=sys.stderr)
    return Robot(name, model, address)


def resolve_live(name=None):
    """Use the selected device unless explicitly overridden. Never start a simulator."""
    with robots.registry() as db:
        name, item = _lookup(db, name)
        if "host" not in item:
            raise ValueError("Select a real robot with pai robot use NAME or run pai env open live --robot NAME.")
        return _resolve(name, item)


def resolve(name=None, *, models=None, virtual=False, create=False, start=False):
    """Prefer the selection, then a compatible robot. Never substitute an explicit name."""
    allowed = robots.MODELS if models is None else [m for m in models if m in robots.MODELS]
    if not allowed:
        raise ValueError("This SDK cannot run any of the requested robot models.")
    with robots.registry() as db:
        items = db["robots"]

        def fits(item):
            return item["model"] in allowed and (not virtual or "id" in item)

        if name is None:
            name = next((n for n in [db["current"], *items] if fits(items[n])), None)
            if name is None:
                if not create:
                    raise ValueError(f"No compatible robot. Run pai robot new {allowed[0]}.")
                name = robots.add(db, allowed[0])
        name, item = _lookup(db, name)
        if not fits(item):
            need = ("virtual " if virtual else "") + " or ".join(allowed)
            raise ValueError(f"{name} cannot run here. Choose a {need} with --robot.")
        return _resolve(name, item, start)


def project_robot(project, target=None):
    """A working folder follows its virtual robot across renames, never name reuse."""
    key = project.get("robot_id")
    if key is None:
        return resolve(target or project.get("robot_name"), virtual=True)
    with robots.registry() as db:
        for name, item in db["robots"].items():
            if key != item.get("id"):
                continue
            if target is not None and target != name:
                raise ValueError(f"This folder uses {name}. Reopen the environment with --robot {target}.")
            return _resolve(name, item)
    raise ValueError("This folder's robot was removed. Reopen the environment with pai env open.")


def register(parser, common):
    from . import cli
    commands = parser.add_subparsers(dest="robot_action", required=True)
    for action, help_text in (
        ("ls", "list your robots and show which one is selected"),
        ("new", "create and start a virtual robot"),
        ("add", "connect to a real robot and save its address"),
        ("rename", "change a robot's local name"),
        ("use", "select a robot and have it nod"),
        ("info", "show a robot's model and address"),
        ("start", "start a virtual robot"),
        ("stop", "stop a virtual robot"),
        ("rm", "forget a robot, stopping it first if virtual"),
        ("doctor", "check the connection to a robot"),
        ("forward", "forward a robot's bridge to a local port"),
    ):
        sub = commands.add_parser(action, parents=[common], help=help_text, description=help_text)
        sub.set_defaults(run=_run)
        if action == "new":
            sub.add_argument("model", choices=robots.MODELS, help="model of the new virtual robot")
        if action != "ls":
            hint = {
                "new": "name for the virtual robot (defaults to the model with a number if needed)",
                "add": "local name for this real robot",
                "rename": "current robot name",
                "use": "robot to select (or pass --robot NAME)",
                "rm": "robot to remove (or pass --robot NAME)",
            }.get(action, "robot name (defaults to the selected robot)")
            sub.add_argument("name", nargs=None if action == "add" else "?", help=hint)
        if action == "add":
            sub.add_argument("host", help="hostname or IP address of the real robot")
        if action == "rename":
            sub.add_argument("new_name", help="new local name for this robot")
        if action == "doctor":
            sub.add_argument("--features", action="store_true", help="also check bridge features")
        if action == "forward":
            sub.add_argument("--port", type=cli._port, default=0, help="local port (default: a free port)")


def _row(db, robot):
    virtual = "id" in db["robots"][robot.name]
    return dict(robot._asdict(), virtual=virtual, current=robot.name == db["current"])


def _line(row):
    mark = "*" if row["current"] else " "
    kind = "virtual" if row["virtual"] else "real"
    return f"{mark} {row['name']}  {row['model']}  {kind}  {row['address'] or 'stopped'}"


def _use(name, as_json):
    from .errors import LampError

    with ExitStack() as stack:
        with robots.registry() as db:
            name, item = _lookup(db, name)
            robot = _resolve(name, item, start=True)
            connection = stack.enter_context(client.connect(robot.address, timeout=5))
            db["current"] = name
            row = _row(db, robot)
        # The selection is saved and the registry unlocked before the nod.
        try:
            # A folded lamp stands for 6.6 s before its 3.1 s nod. Busy
            # simulators can also advance slower than wall time after practice.
            connection.gesture("nod", timeout=15)
        except LampError as error:
            warning = f"Selected {name}, but the nod did not finish: {error}"
            if as_json:
                row["warning"] = warning
            else:
                print(warning, file=sys.stderr)
    print(json.dumps(row) if as_json else _line(row))
    return 0


def _run(args):
    from . import cli
    action = args.robot_action
    name = getattr(args, "name", None)
    if args.target is not None:
        if action in ("ls", "add", "new"):
            raise ValueError(f"Run pai robot {action} without --robot.")
        if name and args.target != name:
            raise ValueError("Choose one robot name. Omit --robot or use the same name.")
        name = args.target
    if action in ("use", "rm", "rename") and not name:
        raise ValueError(f"Name the robot. Run pai robot {action} NAME.")
    if action == "use":
        return _use(name, args.json)
    if action in ("forward", "doctor"):
        robot = resolve(name)
        if not robot.address:
            raise ValueError(f"{robot.name} is stopped. Run pai robot start {robot.name}.")
        args.target = robot.address
        return (cli._doctor if action == "doctor" else cli._forward)(args)

    with robots.registry() as db:
        items = db["robots"]
        if action == "ls":
            rows = [_row(db, _resolve(n, item)) for n, item in items.items()]
            print(json.dumps(rows) if args.json else "\n".join(map(_line, rows)))
            return 0
        if action == "new":
            name = robots.add(db, args.model, name)
        if action == "add":
            if robots.valid(name) in items:
                raise ValueError(f"Robot {name} already exists. Choose another name.")
            host, model = robots.probe(args.host)
            robots.add(db, model, name, host)
        name, item = _lookup(db, name)
        if action in ("start", "stop") and "id" not in item:
            raise ValueError(f"{name} is a real robot. Use its power switch.")
        if action == "rename":
            if robots.valid(args.new_name) in items:
                raise ValueError(f"Robot {args.new_name} already exists. Choose another name.")
            items[args.new_name] = items.pop(name)
            if db["current"] == name:
                db["current"] = args.new_name
            name = args.new_name
        if action in ("stop", "rm") and "id" in item:
            _scope(item)
            sim_background.stop()
        robot = _resolve(name, item, start=action in ("new", "start"))
        row = _row(db, robot)
        if action == "rm":
            del items[name]
            if db["current"] == name:
                db["current"] = next((n for n, v in items.items() if "id" in v), None) or robots.add(db, "lamp")
            row = {"removed": name}
        current = db["current"]
    print(json.dumps(row) if args.json else f"Removed {name}." if action == "rm" else _line(row))
    if action in ("new", "add") and not row["current"] and not args.json:
        print(f"{current} stays selected. To switch, run pai robot use {name}.")
    return 0
