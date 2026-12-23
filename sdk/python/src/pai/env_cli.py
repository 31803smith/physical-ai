"""Local environment commands. Only an explicit test runs the working program."""
from __future__ import annotations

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
    subs = parser.add_subparsers(dest="action", required=True)
    for name, help_text in (("ls", "list available environments"), ("open", "open the viewer and create or reuse a working folder"),
                            ("replay", "watch a saved practice run without running main.py"),
                            ("test", "run this folder's main.py in the simulator")):
        usage = {
            "ls": "List environment IDs, robot models and scoring options. Use --robot NAME to filter by a registered robot.",
            "open": "Run pai env open dj-club to open FILAMENT and create dj-club/ here. Reopening keeps your edits to main.py.",
            "test": "Run pai env test in the working folder to practice at normal speed. For a faster run, use pai env test --speed 4. With --json each line is a JSON event. Program output goes to stderr.",
            "replay": "In the working folder, run pai env replay to watch your latest practice or pai env replay 1 to watch your first. The simulator can stay open.",
        }
        sub = subs.add_parser(name, help=help_text, description=usage[name])
        sub.set_defaults(run=run)
        if name == "ls":
            sub.add_argument("--all", action="store_true", help="include all environments in the catalog")
        if name == "open":
            sub.add_argument("name", help="environment ID, live for a real robot, or a source folder with --trust")
            sub.add_argument("--trust", action="store_true", help="trust a source folder and its future edits, or this version of an environment from the site. Inspect the JavaScript and Python first.")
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
    from . import robot_cli
    if args.action == "ls":
        entries = [data.listing(row) for row in data.catalog()["entries"].values()]
        if not entries:
            raise ValueError("No environments found. Set PAI_ENVIRONMENTS to the absolute path of your environments folder.")
        if not args.all:
            entries = [entry for entry in entries if entry["name"] not in HIDDEN_ENVIRONMENTS]
        if args.target:
            model = robot_cli.resolve(args.target).model
            entries = [entry for entry in entries if model in entry["robots"]]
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
            if args.name == "live" and not args.trust:
                from . import env_live
                return env_live.open_live(args)
            from . import env_publish
            known = data.catalog()["entries"].get(args.name)
            if args.name != "this-computer" and (not known or "folder" in known) and not Path(args.name).is_dir() and env_publish.fetch(args.name, args.trust):
                pass  # Somebody's environment from the site, now registered here.
            elif args.trust:
                args.name = env_new.register_copy(Path(args.name))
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
        raise ValueError(f"Use a regular file for {rel}. Symbolic links are not supported.")
    if optional and not path.exists():
        return None
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f"Missing or unsafe environment input: {rel}")
    return path


def _assets(folder, kind):
    # A compiled room with no external assets has no room/ in the download cache.
    source = _source(folder, kind, directory=True, optional=True)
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
        raise ValueError("The viewer needs a local directory without symbolic links.")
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


def _stage(sim, name, robot_name="NAME"):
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
        f"Close extra viewer tabs and retry. If the problem continues, run pai robot stop {robot_name}, "
        f"then pai env open {name} from the parent of the working folder."
    )


def _thinking(sim, robot_name="NAME"):
    # The running simulator may have been started from a different shell.
    if "sim/env_thinking" not in sim.services():
        return f"Model status unavailable. Run pai robot stop {robot_name} and reopen the environment."
    mode = sim.call("sim/env_thinking", {})["mode"]
    if mode == "deepseek":
        return "Thinking calls send prompts to DeepSeek using your key. API charges apply."
    if mode == "relay":
        return "think_fast and think_slow use the configured relay."
    if mode == "invalid":
        return f"Invalid PAI_DEEPSEEK_API_KEY. Thinking calls return sample answers. Correct the key, run pai robot stop {robot_name} and reopen."
    return "Local practice is ready. Thinking calls return sample answers."


def _open(args):
    from . import sim_background
    name = args.name
    if Path(MARKER).is_file():
        raise ValueError(f"You’re in a working folder. Run pai env test here, or run cd .. before pai env open {name}.")
    try:
        info, folder = data.resolve(name)
    except ValueError as exc:
        if str(exc).startswith("Unknown environment") and "Did you mean" not in str(exc):
            raise ValueError(f"{exc} For a moved or copied project, inspect it and run "
                             "pai env open SOURCE_FOLDER --trust only if you trust the code.") from exc
        raise
    local = data.created(name) == folder.resolve()
    if not local and not env_new.bundled(name):
        raise ValueError(f"{name} has no registered environment source. Inspect {folder} first. "
                         "If you trust its code, run pai env open SOURCE_FOLDER --trust and reopen.")
    items = [item for _, item in data.variations(data.read(folder / "challenge.json"))]
    from . import env_publish
    scored = info.get("scored", any(item.get("rubric") for item in items)) or env_publish.from_site(name)
    data.require_physics(info)
    dest = Path.cwd() / name
    reopening = dest.exists()
    marker = dest / MARKER
    if dest.is_symlink() or (dest.exists() and (not marker.is_file() or marker.is_symlink()
                                                or data.read(marker).get("name") != name)):
        raise ValueError(f"{dest} already exists. Run pai env open {name} from a different folder.")
    from . import robot_cli
    selected = robot_cli.resolve(args.target, models=data.robot_kinds(info), virtual=True, create=True)
    kind = data.require_simulator(info, selected.model)
    data.preflight(kind)
    scene, moment, facts, problem = data.practice(folder, name, 0, kind=kind)
    from .env_robot_guide import club_problem, club_sample
    if name == "dj-club":
        problem = club_problem(problem, kind)
    folder = folder.resolve()
    _source(folder, "starter", directory=True)
    starters = [_source(folder, "starter/main.py"), _source(folder, "starter/facts.json", optional=True)]
    if local:
        from . import env_render
        env_render.ensure_opening(folder, scene, moment, facts)
    robot = robot_cli.resolve(selected.name, models=[kind], virtual=True, start=True).address
    robot_id = os.environ["PAI_ROBOT_ID"]
    with _connect(robot) as sim:
        if _stage(sim, name, selected.name)["playing"]:
            raise ValueError("Wait for practice to finish before opening another environment.")
        thinking = _thinking(sim, selected.name)
        sim.call("sim/scene", scene)
        sensors = env_agent.sensors(sim)
    _viewer(folder, name)
    if not reopening:
        dest.mkdir()
        for source in starters:
            if source is None:
                continue
            if name == "dj-club" and source.name == "facts.json":
                sample = club_sample(data.read(source))
                (dest / source.name).write_text(json.dumps(sample, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            else:
                shutil.copyfile(source, dest / source.name)
    digest = env_output.write_guide(folder, marker, info["title"], items, kind=kind, scored=scored)
    guides = env_agent.write_guides(folder, marker, items, sensors, kind=kind, scored=scored)
    marker.write_text(json.dumps(dict(name=name, version=info["version"], robot=robot, robot_name=selected.name, kind=kind,
                                      robot_id=robot_id, guide_sha256=digest, guides=guides)) + "\n", encoding="utf-8")
    url = f"http://{robot}/?environment={name}&kind={kind}"
    if args.json:
        print(json.dumps(dict(folder=str(dest), viewer=url, robot=robot, robot_name=selected.name, kind=kind, teaser=info["teaser"], problem=problem, thinking=thinking,
                              practice_only=not scored, scenarios=env_output.scenarios(items))))
    else:
        if reopening:
            print(f"Reopened {name} and kept your files. Edit {name}/main.py to continue.")
        label = "" if scored else " · Practice only"
        print(f"{info['title']} · {selected.name} ({kind}){label}\n{info['teaser']}\nViewer: {url}")
        _report(args, "Thinking", thinking)
        if len(items) > 1:
            print(f"{len(items)} practice variations. See {name}/PROBLEM.md for all of them.")
        print(f"Read PROBLEM.md, TOPICS.md and AGENTS.md in {name}/. To practice, run\n  cd {name}\n  pai env test\nEdit main.py and run pai env test again. When finished, run pai robot stop {selected.name}.")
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
        raise ValueError("Run pai env test in the working folder created by pai env open. It must contain main.py and .pai-env.json.")
    if not 0.1 <= args.speed <= 100:
        raise ValueError("Set --speed to a number from 0.1 to 100.")
    env_diagnostics.check_source()
    project = data.read(Path(MARKER))
    name, robot = project["name"], project["robot"]
    info, folder = data.resolve(name)
    data.require_physics(info)
    from . import robot_cli
    selected = robot_cli.project_robot(project, args.target)
    if selected.address != robot or selected.model != project.get("kind", "lamp"):
        raise ValueError(f"Reopen with pai env open {name} --robot {selected.name} from the parent folder.")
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
        state = _stage(sim, name, selected.name)
        if state["scene"] != name or state["playing"]:
            raise ValueError(f"Wait for the current run to finish. From the parent folder, run pai env open {name}.")
        if "sim/env_prepare" not in sim.services():
            raise ValueError(f"Run pai robot stop {selected.name}, then reopen this environment.")
        _report(args, "Thinking", _thinking(sim, selected.name))
        if kind == "reachy-mini":
            _report(args, "Robot", "Reachy Mini has no ring light. Light commands have no effect.")
        if scene.get("music") == "club":
            _report(args, "Music", env_output.CLUB_CROWD_NOTE)
        if scene.get("comedy") is True:
            from .comedy_voice import DEFAULT, VOICES, choice
            source = _source(Path.cwd(), "facts.json", optional=True)
            local = data.read(source) if source else {}
            alias = local.get("voice", DEFAULT)
            if not choice(alias, None):
                raise ValueError("Choose a voice in facts.json from " + ", ".join(VOICES) + ".")
            scene["comedian_voice"] = alias
            facts = dict(facts, voice=alias)
        sim.call("sim/env_prepare", scene)
        sim.publish("sim/facts", facts, latest=True)
        try:
            marker = Path(MARKER)
            sensors = env_agent.sensors(sim)
            guides = env_agent.write_guides(folder, marker, items, sensors, kind=kind,
                                            scored=info.get("scored"))
            if project.get("guides") != guides:
                project["guides"] = guides
                marker.write_text(json.dumps(project) + "\n", encoding="utf-8")
            # Without a rubric the goals are practice feedback, even where official runs have a judge.
            rubric = bool(items[args.variation].get("rubric"))
            _report(args, "Replay", "runs/last.json · pai env replay")
            with env_agent.Run(name, args.variation, moment, args.speed, rubric, scene) as run:
                if kind == "lamp":
                    run.event(dict(t=0, source="lamp", event="light/drawn", value=sensors["light/drawn"]))
                _play(sim, robot, moment, args, rubric=rubric, run=run)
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


def _play(sim, robot, moment, args, *, rubric, run):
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
                    raise LampError("The simulator produced messages faster than the program could read them. Try a lower --speed.")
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
                    raise LampError("Another simulation interrupted practice. Run pai env test again.")
                run.stage(stage)
                if not stage["playing"]:
                    playing = False
                    # Rubric scenarios can use goals solely to record events for the judge.
                    summary = " Rubric not evaluated." if rubric else ""
                    if not rubric and stage["goals"]:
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
