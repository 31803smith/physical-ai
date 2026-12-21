"""Local environment commands. Only an explicit test runs the working program."""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from . import client, env_check, env_new, env_output, env_submit, environments as data
from .errors import LampError
from . import env_diagnostics

MARKER = ".pai-env.json"


def register(commands):
    parser = commands.add_parser("env", help="list, open and practice in simulated environments")
    parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    subs = parser.add_subparsers(dest="action", required=True)
    for name, help_text in (("ls", "list available environments"), ("open", "open the viewer and a starter folder"),
                            ("test", "run this folder's main.py in the simulator")):
        sub = subs.add_parser(name, help=help_text)
        sub.set_defaults(run=run)
        sub.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
        if name == "ls":
            sub.add_argument("--kind", help="filter by robot ID, for example lamp")
        if name == "open":
            sub.add_argument("name")
            sub.add_argument("--no-open", action="store_true", help="print the viewer address without opening it")
        if name == "test":
            sub.add_argument("--variation", type=int, default=0, help="practice variation, starting at 0")
            sub.add_argument("--speed", type=float, default=1, help="simulation speed, 0.1 to 100")
    env_new.register(subs)
    env_check.register(subs)
    env_submit.register(subs)


def run(args):
    if args.target:
        raise ValueError("pai env uses only the local simulator")
    if args.action == "ls":
        entries = [data.listing(row) for row in data.catalog()["entries"].values()]
        if not entries:
            raise ValueError("No environments found. Set PAI_ENVIRONMENTS to the absolute path of your environments folder.")
        if args.kind:
            entries = [entry for entry in entries if entry["robot"] == args.kind]
        if args.json:
            print(json.dumps(entries))
        else:
            for entry in entries:
                status = "scored" if entry["scored"] else "practice only"
                print(f"{entry['name']}  [{status}]  {entry['robot']}  {entry['title']} — {entry['teaser']}")
        return 0
    from . import sim_background
    try:
        if args.action == "open":
            _open(args)
        else:
            _test(args)
    except (OSError, sim_background.SimFailed, KeyError) as error:
        raise LampError(f"Cannot {args.action} environment: {error}") from error
    return 0


def _copy_assets(source, dest):
    for path in source.rglob("*"):
        if path.is_symlink() or not path.is_file() or any(part.startswith(".") for part in path.relative_to(source).parts):
            continue
        if path.suffix.lower() in {".glb", ".gltf", ".bin", ".webp", ".hdr", ".jpg", ".jpeg", ".png", ".json", ".wav", ".mp3", ".ogg"}:
            out = dest / path.relative_to(source)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, out)


def _viewer(folder: Path, name: str, *, target=None, trusted=False):
    from . import env_preview, sim_background, testing
    pages = testing.mirror_pages()
    if not pages:
        raise ValueError("This SDK has no Mirror build. Install the SDK wheel or build sdk/apps/mirror.")
    if target is None:
        target = sim_background.folder().resolve() / "environment-viewer"
    # Serve a private copy. Never put a working program or an arbitrary repository under the web root.
    shutil.copytree(pages, target, dirs_exist_ok=True)
    env_preview.select(folder, name, target, trusted=trusted)
    for prefix in ("rooms", "mirror/rooms"):
        dest = target / prefix
        dest.mkdir(parents=True, exist_ok=True)
        if prefix == "mirror/rooms":
            for surface in (pages / "rooms").glob("surface-*.webp"):
                shutil.copyfile(surface, dest / surface.name)
        _copy_assets(folder / "room", dest)
        shutil.copyfile(folder / "picture.jpg", dest / f"{name}.jpg")
    if (folder / "voices").is_dir():
        _copy_assets(folder / "voices", target / "voices" / name)
    return target


def _connect(robot):
    if not re.fullmatch(r"127\.0\.0\.1:[0-9]{1,5}", robot):
        raise ValueError("Expected a local simulator")
    sim = client.connect(robot)
    if sim.server_info.get("name") != client.SIMULATED_BRIDGE:
        sim.close()
        raise ValueError("Expected a pai simulator")
    return sim


def _open(args):
    from . import sim_background
    name = args.name
    if Path(MARKER).is_file():
        raise ValueError(f"Already in a project. Run pai env test here or cd .. before pai env open {name}.")
    info, folder = data.resolve(name)
    items = [item for _, item in data.variations(data.read(folder / "challenge.json"))]
    scored = info.get("scored", any(item.get("rubric") for item in items))
    data.require_physics(info)
    dest = Path.cwd() / name
    reopening = dest.exists()
    marker = dest / MARKER
    if dest.is_symlink() or (dest.exists() and (not marker.is_file() or marker.is_symlink()
                                                or data.read(marker).get("name") != name)):
        raise ValueError(f"{dest} already exists. Run pai env open from another directory.")
    scene, _, _, problem = data.practice(folder, name, 0)
    if not (folder / "starter" / "main.py").is_file():
        raise ValueError(f"No starter for {name}")
    viewer = sim_background.folder().resolve() / "environment-viewer"
    viewer.mkdir(parents=True, exist_ok=True)
    # The simulator checks for an index at startup. Only switch viewers after
    # it accepts the scene, so a failed open leaves the active preview alone.
    if not (viewer / "index.html").exists():
        (viewer / "index.html").touch()
    said, started = sim_background.start(["--mirror", str(viewer)])
    robot = said["robot"]
    if not started and said.get("mirror") != str(viewer):
        raise ValueError("Another simulator is running. Run pai sim stop, then retry pai env open.")
    try:
        with _connect(robot) as sim:
            if sim.latest("sim/stage").get("playing"):
                raise ValueError("A practice run is still playing. Finish it before opening another environment.")
            sim.call("sim/scene", scene)
        if not dest.exists():
            dest.mkdir()
            for filename in ("main.py", "facts.json"):
                source = folder / "starter" / filename
                if filename == "main.py" or source.is_file():
                    shutil.copyfile(source, dest / filename)
        _viewer(folder, name)
        digest = env_output.write_guide(folder, marker, info["title"], items)
        marker.write_text(json.dumps(dict(name=name, version=info["version"], robot=robot,
                                          guide_sha256=digest)) + "\n", encoding="utf-8")
    except BaseException:
        if started:
            sim_background.stop(int(robot.split(":")[1]))
        raise
    url = f"http://{robot}/?environment={name}"
    if args.json:
        print(json.dumps(dict(folder=str(dest), viewer=url, robot=robot, problem=problem,
                              practice_only=not scored, scenarios=env_output.scenarios(items))))
    else:
        if reopening:
            print(f"Reopened {name} and kept your files. Edit {name}/main.py to continue.")
        label = "" if scored else " · Practice only"
        print(f"{info['title']}{label}\n{problem}\nViewer: {url}")
        if len(items) > 1:
            print(f"{len(items)} practice scenarios. See {name}/PROBLEM.md for all of them.")
        print(f"Read {name}/PROBLEM.md and edit {name}/main.py, then run:\n  cd {name}\n  pai env test\nStop with pai sim stop.")
        if not args.no_open:
            _browse(url, name)


def _browse(url, name):
    try:
        opened = webbrowser.open(url)
    except (webbrowser.Error, OSError):
        opened = False
    if not opened:
        print(f"No browser opened. Visit {url} or run pai env test in {name} without a viewer.", file=sys.stderr)


def _test(args):
    from . import sim_background
    if not Path(MARKER).is_file() or not Path("main.py").is_file():
        raise ValueError("Change to the folder containing main.py and .pai-env.json, then run pai env test.")
    if not 0.1 <= args.speed <= 100:
        raise ValueError("Choose a speed from 0.1 to 100")
    env_diagnostics.check_source()
    project = data.read(Path(MARKER))
    name, robot = project["name"], project["robot"]
    info, folder = data.resolve(name)
    data.require_physics(info)
    if {"robot": robot, "where": "background"} not in sim_background.running():
        raise ValueError(f"Reopen with pai env open {name} from the parent folder.")
    scene, moment, facts, _ = data.practice(folder, name, args.variation)
    items = [item for _, item in data.variations(data.read(folder / "challenge.json"))]
    if len(items) > 1:
        for line in env_output.scenarios(items):
            _report(args, "Scenario", line)
    with _connect(robot) as sim:
        state = sim.latest("sim/stage")
        if state["scene"] != name or state["playing"]:
            raise ValueError(f"Finish any current run and reopen {name} from the parent folder.")
        if "sim/env_prepare" not in sim.services():
            raise ValueError("Stop the older simulator with pai sim stop and reopen this environment.")
        sim.call("sim/env_prepare", scene)
        sim.publish("sim/facts", facts, latest=True)
        try:
            _play(sim, robot, moment, args, scored=info.get("scored", bool(items[args.variation].get("rubric"))))
        finally:
            with contextlib.suppress(LampError):
                sim.publish("sim/facts", {}, latest=True)


_output_lock = threading.Lock()


def _write_line(text):
    with _output_lock:
        print(text, flush=True)


def _relay_program(stream):
    # Python -u can write a print's text and newline separately. Relay complete
    # lines so a simultaneous simulator event cannot split the program's output.
    with stream:
        for line in stream:
            _write_line(line.removesuffix("\n"))


def _report(args, event, message):
    if args.json:
        _write_line(json.dumps({"event": event, "message": message}))
    else:
        _write_line(f"{event}  {message}")


def _play(sim, robot, moment, args, *, scored):
    _report(args, "Practice", f"{args.variation} · {moment['title']}")
    with sim.listen(env_output.ACTIONS, timeout=5, queue_size=4096) as events:
        # The simulator has processed our subscription before main.py can publish.
        sim.call("sim/scene", {})
        env = {**os.environ, "ROBOT": robot, "PAI_ENV_PRACTICE": "1"}
        env["PAI_ENV_READY"] = "1"
        program = subprocess.Popen([sys.executable, "-u", "main.py"], env=env,
                                   stdout=sys.stderr if args.json else subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, errors="replace")
        diagnostics = env_diagnostics.Diagnostics(program)
        relay = None
        if program.stdout is not None:
            relay = threading.Thread(target=_relay_program, args=(program.stdout,), daemon=True)
            relay.start()
        playing = False
        try:
            diagnostics.wait()
            initial = sim.call("sim/play", {"moment": moment["name"], "speed": args.speed})
            playing = True
            for entry in events:
                if events.dropped:
                    raise LampError("Practice output overflowed. Retry at a lower speed.")
                diagnostics.check()
                if "stage" not in entry:
                    topic = entry["event"]
                    _report(args, topic, env_output.describe(topic, entry["value"]))
                    continue
                stage = entry["stage"]
                if stage["run"] != initial["run"]:
                    playing = False
                    raise LampError("Practice interrupted by another simulation")
                if not stage["playing"]:
                    playing = False
                    # Rubric scenarios can use goals solely to record events for the judge.
                    summary = " Rubric not evaluated." if scored else ""
                    if not scored and stage["goals"]:
                        goals = stage["goals"]
                        for goal in goals:
                            _report(args, goal["status"], goal["say"])
                        met = sum(goal["status"] == "met" for goal in goals)
                        summary = f" {met}/{len(goals)} goals met."
                    _report(args, "Finished", f"{stage['elapsed_s']:g}s, {stage['step']} steps.{summary} No official score.")
                    return
        finally:
            if program.poll() is None:
                program.terminate()
                try:
                    program.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    program.kill()
                    program.wait()
            diagnostics.reader.join(timeout=1)
            if relay is not None:
                relay.join(timeout=1)
            if playing:
                with contextlib.suppress(LampError):
                    sim.call("sim/play", {"stop": True})
