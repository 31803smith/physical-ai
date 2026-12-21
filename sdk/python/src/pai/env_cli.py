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
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

from . import client, env_agent, env_check, env_new, env_output, env_submit, environments as data
from ._version import DISTRIBUTION, __version__
from .errors import LampError, Timeout, UnknownTopic
from . import env_diagnostics

MARKER = ".pai-env.json"

# Remove a line to bring that environment back to the default listing.
HIDDEN_ENVIRONMENTS = {
    "bedside-table",
    "home-gym",
    "home-office-night",
    "hotel-front-desk",
    "house-party",
    "kitchen-counter",
    "living-room",
    "meeting-room",
    "museum-exhibit",
    "office-reception",
    "photo-booth",
    "poker-night",
    "repair-shop",
    "vet-reception",
}


def register(commands):
    parser = commands.add_parser("env", help="create environments, practice locally and submit programs",
                                 description="Run pai env ls to find an environment ID. Try FILAMENT with pai env open dj-club. To build your own environment, start with pai env new --help.")
    parser.epilog = f"{DISTRIBUTION} {__version__}"
    parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print machine-readable JSON")
    subs = parser.add_subparsers(dest="action", required=True)
    for name, help_text in (("ls", "list available environments"), ("open", "open the viewer and create or reuse a working folder"),
                            ("replay", "watch a saved practice run without running main.py"),
                            ("test", "run this folder's main.py in the simulator")):
        usage = {
            "ls": "List environment IDs, robot types and scoring options. Run pai env ls --kind lamp to see lamp environments.",
            "open": "Run pai env open dj-club to open FILAMENT and create dj-club/ here. Reopening keeps your edits to main.py.",
            "test": "Run pai env test in the working folder to practice at normal speed. For a faster run, use pai env test --speed 4.",
            "replay": "In the working folder, run pai env replay to watch your latest practice or pai env replay 1 to watch your first. The simulator can stay open.",
        }
        sub = subs.add_parser(name, help=help_text, description=usage[name])
        sub.set_defaults(run=run)
        sub.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                         help="print one JSON object per event" if name == "test" else "print the result as JSON")
        if name == "ls":
            sub.add_argument("--all", action="store_true", help="include all environments in the catalog")
            sub.add_argument("--kind", help="filter by robot ID, for example lamp")
        if name == "open":
            sub.add_argument("name", help="environment ID from pai env ls")
            sub.add_argument("--kind", help="robot ID, e.g. lamp or reachy-mini. Omit to choose interactively.")
        if name == "replay":
            sub.add_argument("recording", nargs="?", default="last", help="run number or last (default)")
        if name in ("open", "replay"):
            sub.add_argument("--no-open", action="store_true", help="print the viewer address without opening it")
        if name == "test":
            sub.add_argument("--variation", type=int, default=0, help="practice variation, starting at 0")
            sub.add_argument("--speed", type=float, default=1, help="speed multiplier, 0.1 to 100 (default 1)")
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
        if not args.all:
            entries = [entry for entry in entries if entry["name"] not in HIDDEN_ENVIRONMENTS]
        if args.kind:
            entries = [entry for entry in entries if args.kind in entry["robots"]]
        if args.json:
            print(json.dumps(entries))
        else:
            for entry in entries:
                status = "scored" if entry["scored"] else "practice only"
                print(f"{entry['name']}  [{status}]  {', '.join(entry['robots'])}  {entry['title']} — {entry['teaser']}")
        return 0
    from . import sim_background
    try:
        if args.action == "open":
            _open(args)
        elif args.action == "replay":
            from .env_replay import replay
            replay(args)
        else:
            _test(args)
    except (OSError, sim_background.SimFailed, KeyError) as error:
        raise LampError(f"Cannot {args.action} environment: {error}") from error
    return 0


def _source(folder, rel, *, directory=False, optional=False):
    path = folder / rel
    if not path.is_relative_to(folder) or path.is_symlink() or path.resolve() != path:
        raise ValueError(f"Expected a regular, unlinked environment input: {rel}")
    if optional and not path.exists():
        return None
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f"Missing or unsafe environment input: {rel}")
    return path


def _assets(folder, kind):
    source = _source(folder, kind, directory=True, optional=kind == "voices")
    if source is None:
        return
    allowed = {".glb", ".gltf", ".bin", ".webp", ".hdr", ".jpg", ".jpeg", ".png", ".json", ".wav", ".mp3", ".ogg"}
    for path in source.rglob("*"):
        rel = path.relative_to(source)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(f"Unsafe link under {kind}: {rel}")
        if not path.is_dir() and path.suffix.lower() in allowed:
            yield _source(folder, path.relative_to(folder)), rel


def _copy_assets(assets, dest):
    for path, rel in assets:
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, out)


def _viewer(folder: Path, name: str, *, target=None, trusted=False):
    from . import env_preview, sim_background, testing
    pages = testing.mirror_pages()
    if not pages:
        raise ValueError("This SDK has no Mirror build. Install the SDK wheel or build sdk/apps/mirror.")
    folder = folder.resolve()
    picture = _source(folder, "picture.jpg")
    room = list(_assets(folder, "room"))
    voices = list(_assets(folder, "voices"))
    if target is None:
        target = sim_background.folder().resolve() / "environment-viewer"
    if target.is_symlink():
        raise ValueError("Expected a regular viewer directory")
    target.parent.mkdir(parents=True, exist_ok=True)
    # Never merge a selection with the last room. Prepare outside the web root.
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "next"
        shutil.copytree(pages, stage)
        env_preview.select(folder, name, stage, trusted=trusted)
        for prefix in ("rooms", "mirror/rooms"):
            dest = stage / prefix
            dest.mkdir(parents=True, exist_ok=True)
            if prefix == "mirror/rooms":
                for surface in (pages / "rooms").glob("surface-*.webp"):
                    shutil.copyfile(surface, dest / surface.name)
            _copy_assets(room, dest)
            shutil.copyfile(picture, dest / f"{name}.jpg")
        _copy_assets(voices, stage / "voices" / name)
        old = Path(tmp) / "previous"
        if target.exists():
            target.rename(old)
        try:
            stage.rename(target)
        except BaseException:
            if old.exists():
                old.rename(target)
            raise
    return target


def _connect(robot):
    if not re.fullmatch(r"127\.0\.0\.1:[0-9]{1,5}", robot):
        raise ValueError("Expected a local simulator")
    sim = client.connect(robot, timeout=12)
    if sim.server_info.get("name") != client.SIMULATED_BRIDGE:
        sim.close()
        raise ValueError("Expected a pai simulator")
    return sim


def _stage(sim, name):
    # Opening more than one viewer can delay the retained stage snapshot.
    # Retry only this read, before preparing the scene or running user code.
    for timeout in (2, 8):
        try:
            state = sim.latest("sim/stage", timeout=timeout)
        except (Timeout, UnknownTopic):
            continue
        if isinstance(state, dict) and isinstance(state.get("playing"), bool) and state.get("scene"):
            return state
    raise LampError(
        "The simulator did not report its stage (sim/stage) within 10 seconds. "
        "Close extra viewer tabs and retry. If it persists, run pai sim stop, "
        f"then pai env open {name} from the parent of the working folder."
    )


def _thinking(sim):
    # The running simulator may have been started from a different shell.
    if "sim/env_thinking" not in sim.services():
        return "Unknown mode. Run pai sim stop and reopen to update the simulator."
    mode = sim.call("sim/env_thinking", {})["mode"]
    if mode == "deepseek":
        return "think_fast and think_slow send prompts to DeepSeek using your key. API charges apply."
    if mode == "relay":
        return "think_fast and think_slow use the configured relay."
    if mode == "invalid":
        return "Invalid PAI_DEEPSEEK_API_KEY. Thinking calls return sample answers. Correct the key, run pai sim stop and reopen."
    return "Local practice is ready. Thinking calls return sample answers."


def _choose_kind(info, requested, previous, interactive):
    if requested is not None:
        return data.require_simulator(info, requested)
    choices = [k for k in data.robot_kinds(info) if k in data.SIMULATED]
    default = previous if previous in choices else data.require_simulator(info)
    if not interactive or len(choices) == 1:
        return default
    print(f"Choose a robot for {info['title']}", file=sys.stderr)
    for i, kind in enumerate(choices, 1):
        print(f"  {i}. {kind}", file=sys.stderr)
    print(f"Number or robot ID [{default}]: ", end="", file=sys.stderr, flush=True)
    line = sys.stdin.readline()
    if not line:
        raise ValueError("No selection. Run pai env open again with --kind.")
    answer = line.strip() or default
    for i, kind in enumerate(choices, 1):
        if answer in (str(i), kind):
            return kind
    raise ValueError(f"Choose a robot by number or ID: {', '.join(choices)}.")


def _open(args):
    from . import sim_background
    name = args.name
    if Path(MARKER).is_file():
        raise ValueError(f"Already in a project. Run pai env test here or cd .. before pai env open {name}.")
    try:
        info, folder = data.resolve(name)
    except ValueError as exc:
        if str(exc).startswith("Unknown environment"):
            raise ValueError(f"{exc} For a moved or copied project, inspect it and run "
                             "pai env import <source-folder> --trust only if you trust the code.") from exc
        raise
    local = data.created(name) == folder.resolve()
    if not local and not env_new.bundled(name):
        raise ValueError(f"{name} has no registered room. Inspect {folder} first. "
                         "If you trust its code, run pai env import <source-folder> --trust and reopen.")
    items = [item for _, item in data.variations(data.read(folder / "challenge.json"))]
    scored = info.get("scored", any(item.get("rubric") for item in items))
    data.require_physics(info)
    dest = Path.cwd() / name
    reopening = dest.exists()
    marker = dest / MARKER
    if dest.is_symlink() or (dest.exists() and (not marker.is_file() or marker.is_symlink()
                                                or data.read(marker).get("name") != name)):
        raise ValueError(f"{dest} already exists. Run pai env open from another directory.")
    previous = data.read(marker).get("kind") if reopening else None
    kind = _choose_kind(info, args.kind, previous, not args.json and sys.stdin is not None and sys.stdin.isatty())
    data.preflight(kind)
    scene, moment, facts, problem = data.practice(folder, name, 0, kind=kind)
    folder = folder.resolve()
    _source(folder, "starter", directory=True)
    starters = [_source(folder, "starter/main.py"), _source(folder, "starter/facts.json", optional=True)]
    if local:
        from . import env_render
        env_render.ensure_opening(folder, scene, moment, facts)
    viewer = sim_background.folder().resolve() / "environment-viewer"
    if viewer.is_symlink() or (viewer / "index.html").is_symlink():
        raise ValueError("Expected an unlinked viewer directory and index")
    viewer.mkdir(parents=True, exist_ok=True)
    # The simulator checks for an index at startup. Only switch viewers after
    # it accepts the scene, so a failed open leaves the active preview alone.
    if not (viewer / "index.html").exists():
        (viewer / "index.html").touch()
    # Keep stale browser tabs from reconnecting to a new session on 8765.
    # An existing background session keeps its original address.
    said, started = sim_background.start(["--mirror", str(viewer), "--port", "0"])
    robot = said["robot"]
    if not started and said.get("mirror") != str(viewer):
        raise ValueError("Another simulator is running. Run pai sim stop, then retry pai env open.")
    try:
        with _connect(robot) as sim:
            if _stage(sim, name)["playing"]:
                raise ValueError("A practice run is still playing. Finish it before opening another environment.")
            thinking = _thinking(sim)
            sim.call("sim/scene", scene)
            sensors = env_agent.sensors(sim)
        _viewer(folder, name)
        if not reopening:
            dest.mkdir()
            for source in starters:
                if source is not None:
                    shutil.copyfile(source, dest / source.name)
        digest = env_output.write_guide(folder, marker, info["title"], items, kind=kind)
        guides = env_agent.write_guides(folder, marker, items, sensors, kind=kind)
        marker.write_text(json.dumps(dict(name=name, version=info["version"], robot=robot, kind=kind,
                                          guide_sha256=digest, guides=guides)) + "\n", encoding="utf-8")
    except BaseException:
        if started:
            sim_background.stop(int(robot.split(":")[1]))
        raise
    url = f"http://{robot}/?environment={name}&kind={kind}"
    if args.json:
        print(json.dumps(dict(folder=str(dest), viewer=url, robot=robot, kind=kind, teaser=info["teaser"], problem=problem, thinking=thinking,
                              practice_only=not scored or kind != "lamp", scenarios=env_output.scenarios(items))))
    else:
        if reopening:
            print(f"Reopened {name} and kept your files. Edit {name}/main.py to continue.")
        label = "" if scored and kind == "lamp" else " · Practice only"
        print(f"{info['title']} · {kind}{label}\n{info['teaser']}\nViewer: {url}")
        _report(args, "Thinking", thinking)
        if len(items) > 1:
            print(f"{len(items)} practice variations. See {name}/PROBLEM.md for all of them.")
        print(f"Read PROBLEM.md, TOPICS.md and AGENTS.md in {name}/. To try the starter, run\n  cd {name}\n  pai env test\nEdit main.py and run pai env test again. When finished, run pai sim stop.")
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
    if Path(MARKER).is_symlink() or not Path(MARKER).is_file() or not Path("main.py").is_file():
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
    kind = data.require_simulator(info, project.get("kind", "lamp"))
    data.preflight(kind)
    scene, moment, facts, _ = data.practice(folder, name, args.variation, kind=kind)
    items = [item for _, item in data.variations(data.read(folder / "challenge.json"))]
    if len(items) > 1:
        for line in env_output.scenarios(items):
            _report(args, "Scenario", line)
    with _connect(robot) as sim:
        state = _stage(sim, name)
        if state["scene"] != name or state["playing"]:
            raise ValueError(f"Finish any current run and reopen {name} from the parent folder.")
        if "sim/env_prepare" not in sim.services():
            raise ValueError("Stop the older simulator with pai sim stop and reopen this environment.")
        _report(args, "Thinking", _thinking(sim))
        if kind == "reachy-mini":
            _report(args, "Robot", "Reachy Mini has no ring light. Light commands have no effect.")
        if scene.get("music") == "club":
            _report(args, "Music", env_output.CLUB_CROWD_NOTE)
        sim.call("sim/env_prepare", scene)
        sim.publish("sim/facts", facts, latest=True)
        try:
            marker = Path(MARKER)
            sensors = env_agent.sensors(sim)
            guides = env_agent.write_guides(folder, marker, items, sensors, kind=kind)
            if project.get("guides") != guides:
                project["guides"] = guides
                marker.write_text(json.dumps(project) + "\n", encoding="utf-8")
            scored = info.get("scored", bool(items[args.variation].get("rubric")))
            _report(args, "Replay", "runs/last.json · pai env replay")
            with env_agent.Run(name, args.variation, moment, args.speed, scored, scene) as run:
                if kind == "lamp":
                    run.event(dict(t=0, source="lamp", event="light/drawn", value=sensors["light/drawn"]))
                _play(sim, robot, moment, args, scored=scored, run=run)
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


def _play(sim, robot, moment, args, *, scored, run):
    _report(args, "Practice", f"{args.variation} · {moment['title']}")
    with sim.listen(env_output.ACTIONS, timeout=5, queue_size=4096) as events:
        # The simulator has processed our subscription before main.py can publish.
        sim.call("sim/scene", {})
        from .sim_relay import SECRET_NAMES

        env = {k: v for k, v in os.environ.items() if k not in SECRET_NAMES}
        env.update(ROBOT=robot, PAI_ENV_PRACTICE="1")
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
                    run.event(entry)
                    if entry.get("quiet"):
                        continue
                    topic = entry["event"]
                    _report(args, topic, env_output.describe(topic, entry["value"]))
                    continue
                stage = entry["stage"]
                if stage["run"] != initial["run"]:
                    playing = False
                    raise LampError("Practice interrupted by another simulation")
                run.stage(stage)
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
