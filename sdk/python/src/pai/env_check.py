"""Validate and play public practice data. Never submit a program."""
from __future__ import annotations

from contextlib import closing
import json
import math
import os
from pathlib import Path
import re
import secrets
import shlex
import signal
import subprocess
import sys
import tempfile
import time

from . import environments as data, sim_files
from .errors import LampError


def register(subparsers):
    cmd = subparsers.add_parser("check", help="check an environment source folder",
                                 description="Run pai env check environments/my-place to check the source and run both examples locally. Only check code you trust.")
    cmd.add_argument("folder", type=Path, nargs="?", default=Path("."), help="environment source folder (default: .)")
    cmd.add_argument("--speed", type=float, default=1, help="practice speed, 0.1 to 100 (default 1)")
    cmd.add_argument("--write-physics", action="store_true", help="update physics.json from the kit geometry before practice")
    cmd.add_argument("--write-picture", action="store_true", help="replace picture.jpg with the opening view from Chrome")
    cmd.add_argument("--require-render", action="store_true", help="fail if Chrome cannot draw the environment")
    cmd.add_argument("--require-score", action="store_true", help="require a score comparison between good.py and weak.py")
    cmd.set_defaults(run=run)


def _text(obj, key, where):
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: expected nonempty {key}")
    return value


def _picture(folder):
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise ValueError("Install Pillow to render picture.jpg") from exc
    try:
        with Image.open(folder / "picture.jpg", formats=["JPEG"]) as image:
            if image.width * image.height > 32_000_000:
                raise ValueError("picture.jpg exceeds 32 megapixels")
            image.load()
            card = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), (320, 180))
            card.load()
            return list(image.size)
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError(f"Cannot render picture.jpg: {exc}") from exc


def _allowed(path, folder):
    name = folder.name
    rel = path.as_posix()
    if rel in {"environment.json", "physics.json", "scene.json", "challenge.json", "picture.jpg", "README.md", "NOTES.md", "AGENTS.md", "CLAUDE.md",
               "starter/main.py", "starter/facts.json", "examples/good.py", "examples/weak.py", f"room/{name}.ts"}:
        return True
    if path.parent == Path("room"):
        if path.suffix == ".ts" and path.name.startswith(name + "-"):
            # A builder can import a companion module from its own room folder.
            main = folder / "room" / f"{name}.ts"
            return (not main.is_symlink() and main.is_file() and
                    re.search(r"""from\s*['"]\./""" + re.escape(path.stem) + r"""(?:\.ts)?['"]""",
                              main.read_text(encoding="utf-8")))
        return path.suffix.lower() in {".glb", ".gltf", ".bin", ".hdr", ".webp", ".jpg", ".jpeg", ".png"}
    return (len(path.parts) == 4 and path.parts[0] == "voices" and re.fullmatch(r"v[0-9]+", path.parts[2])
            and (path.name == "manifest.json" or path.suffix.lower() in {".wav", ".mp3", ".ogg"}))


def _validate(folder, kind=None):
    name = folder.name
    if not sim_files.valid_id(name):
        raise ValueError("Name the folder with lowercase words separated by hyphens.")
    for path in folder.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Unexpected symlink: {path}")
        if not path.is_dir() and (not path.is_file() or not _allowed(path.relative_to(folder), folder)):
            raise ValueError(f"Unexpected file {path.relative_to(folder)}. Move it outside the environment folder.")
    info = data.read(folder / "environment.json")
    kind = data.require_simulator(info, kind)
    for key in ("name", "title", "author", "teaser", "version"):
        _text(info, key, "environment.json")
    if info["name"] != name or not re.fullmatch(r"\d+\.\d+\.\d+(?:-[\w.-]+)?(?:\+[\w.-]+)?", info["version"]):
        raise ValueError(f"environment.json needs name {name} and a version like 1.0.0")
    for program in ("starter/main.py", "examples/good.py", "examples/weak.py"):
        src = (folder / program).read_text(encoding="utf-8")
        if not src.strip():
            raise ValueError(f"Empty {program}")
        compile(src, program, "exec")
    if (folder / "starter/facts.json").exists():
        data.read(folder / "starter/facts.json")
    room = folder / "room" / f"{name}.ts"
    source = room.read_text(encoding="utf-8")
    if not re.search(r"(?m)^\s*export\s+(?:async\s+)?(?:function|const)\s+build\b", source):
        raise ValueError(f"{room.name} must export build(ctx)")
    for asset in re.findall(r"/mirror/rooms/([\w.-]+\.(?:glb|hdr|webp|jpg|png|bin|gltf))", source):
        if not (room.parent / asset).is_file():
            raise ValueError(f"Missing room/{asset}")
    size = _picture(folder)
    scene = data.read(folder / "scene.json")
    if not isinstance(scene.get("moments"), list) or "place" not in scene or scene.get("name") != name:
        raise ValueError(f"scene.json needs name {name}, place and moments")
    try:
        sim_files.load(scene, {})
    except ValueError as exc:
        if isinstance(exc.__cause__, KeyError):
            raise ValueError(f"scene.json: missing {exc.__cause__}. Include inherited place fields.") from exc
        raise ValueError(f"scene.json: {exc}") from exc
    job = data.read(folder / "challenge.json")
    if job.get("room") != name or job.get("starter") != "starter/" or not isinstance(job.get("facts"), dict):
        raise ValueError(f"challenge.json needs room {name}, starter/ and a facts object")
    if not isinstance(job.get("practice"), list) or not job["practice"]:
        raise ValueError("Add at least one practice scenario to challenge.json.")
    seen = set()
    cases = []
    for base in job["practice"]:
        if not isinstance(base, dict) or not sim_files.valid_id(base.get("name")) or base["name"] in seen:
            raise ValueError("Give each practice scenario a unique lowercase name.")
        seen.add(base["name"])
        variants = base.get("variants", [])
        if not isinstance(variants, list) or not all(isinstance(v, dict) for v in variants):
            raise ValueError(f"{base['name']}: expected a list of variant objects")
        for patch in [{}, *variants]:
            index = len(cases)
            item = {**base, **patch}
            for key in ("title", "problem"):
                _text(item, key, f"practice {index}")
            scene, moment, facts, _ = data.practice(folder, name, index, kind=kind)
            if not isinstance(facts, dict):
                raise ValueError(f"practice {index}: expected facts object")
            try:
                sim_files.load(scene, {})
            except ValueError as exc:
                raise ValueError(f"practice {index} ({base['name']}): {exc}") from exc
            cases.append((scene, moment, facts, item))
    return size, cases


def _stop(proc):
    if os.name == "posix":
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    elif proc.poll() is None:
        # On Windows a venv launcher can own a second Python process that
        # keeps cwd and stderr open. Stop our example tree before cleaning up.
        if os.name == "nt":
            taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
            try:
                subprocess.run([str(taskkill), "/PID", str(proc.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
            except (OSError, subprocess.TimeoutExpired):
                pass
        if proc.poll() is None:
            proc.terminate()
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def _play(path, scene, moment, facts, speed):
    from . import testing, reachy_body, sim_services
    record = dict(said=[], actions=[], light=[], moves=[])
    with closing(testing.lamp_bridge(record=False, trust=secrets.token_hex(24))) as bridge, tempfile.TemporaryDirectory() as tmp:
        testing.FakeBody(bridge)
        testing.FakeRing(bridge)
        testing.FakeAgent(bridge)
        testing.seed_catalog(bridge)
        sim_services.SimServices(bridge)
        player = reachy_body.room(bridge, background=False)
        player.local_practice = True
        player.scene(scene)
        if not any(channel["topic"] == "sim/facts" for channel in bridge.channels.values()):
            bridge.add_topic("sim/facts", kind="latest")
        bridge.emit("sim/facts", facts, keep=True)

        def emitted(topic, msg):
            if not player.playing or not isinstance(msg, dict):
                return
            at = round(player.t, 3)
            if topic in ("voice/heard", "voice/said") and msg.get("finished", True):
                who = "lamp" if topic == "voice/said" else msg.get("who", "guest")
                record["said"].append(dict(t=at, who=who, text=msg.get("text", "")))
            elif topic == "light/drawn" and (not record["light"] or
                    any(record["light"][-1].get(k) != msg.get(k) for k in ("colour", "level", "on"))):
                record["light"].append({**msg, "t": at})
            elif topic == "body/gesture" and msg.get("state") == "began":
                record["moves"].append(dict(t=at, body=msg.get("name")))

        def published(topic, msg):
            if player.playing:
                record["actions"].append(dict(t=round(player.t, 3), topic=topic, value=msg))

        bridge.on_emit.append(emitted)
        bridge.on_publish.append(published)
        root = Path(tmp)
        (root / "main.py").write_bytes(path.read_bytes())
        (root / "facts.json").write_text(json.dumps(facts), encoding="utf-8")
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "WINDIR", "LANG") if k in os.environ}
        # Use the same SDK as the checker even in a source-only checkout.
        env.update(PYTHONPATH=str(Path(__file__).resolve().parents[1]),
                   HOME=tmp, USERPROFILE=tmp, ROBOT=f"127.0.0.1:{bridge.port}", PYTHONUTF8="1")
        # Windows may still hold inherited stderr while the worker exits.
        # Keep it out of the example directory and delete on last close.
        with tempfile.TemporaryFile(mode="w+b") as log:
            proc = subprocess.Popen([sys.executable, "-u", "main.py"], cwd=root, env=env,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=log,
                                    start_new_session=os.name == "posix")
            try:
                # Give a cold interpreter time to connect before starting the
                # scenario. A program need not connect, so bound this wait.
                ready_by = time.monotonic() + 5
                while proc.poll() is None and time.monotonic() < ready_by:
                    with bridge.lock:
                        if bridge.clients:
                            break
                    time.sleep(0.02)
                # Allow the connected program to install its listeners.
                time.sleep(0.5)
                start = player.play({"moment": moment["name"], "speed": speed})
                deadline = time.monotonic() + 15
                progress = 0.
                # One clock driver for headless checks. Aim for a tick every 0.1
                # simulated seconds, capped at 50 Hz to bound the work at high speed.
                interval = max(0.02, 0.1 / max(1, speed))
                if player.physics:
                    interval = min(interval, .4 / speed)
                while True:
                    if proc.poll() not in (None, 0):
                        log.seek(max(0, log.tell() - 1200))
                        raise ValueError(f"{path.name} exited {proc.returncode}: {log.read().decode(errors='replace')}")
                    # A delayed wakeup must not jump over input events and their
                    # response windows. Catch up in bounded steps, yielding between them.
                    now = time.monotonic()
                    player.last = max(player.last, now - interval)
                    state = player.advance(now)
                    if state["elapsed_s"] > progress:
                        progress = state["elapsed_s"]
                        deadline = now + 15
                    if state["run"] != start["run"] or time.monotonic() > deadline:
                        raise ValueError(f"{path.name}: interrupted or timed out")
                    if not state["playing"]:
                        if state["elapsed_s"] + 0.01 < moment["lasts"]:
                            raise ValueError(f"{path.name}: playback ended early")
                        return state["goals"], record
                    time.sleep(max(0.001, player.last + interval - time.monotonic()))
            finally:
                _stop(proc)


def _score(item, goals, record):
    command = os.environ.get("PAI_ENV_JUDGE")
    if item.get("rubric") and command:
        payload = json.dumps({"challenge": item, "run": record})
        try:
            result = subprocess.run(shlex.split(command), input=payload, text=True, stdout=subprocess.PIPE,
                                    timeout=420, check=True)
        except subprocess.SubprocessError as exc:
            raise ValueError("The configured judge failed or timed out") from exc
        score = json.loads(result.stdout)["score"]
        if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 100:
            raise ValueError("Invalid judge score")
        return "judge", score
    if goals and not item.get("rubric"):
        return "goals", sum(g["status"] == "met" for g in goals)
    return "unavailable", None


def _print_geometry(geometry):
    print(f"Solids ({len(geometry['solids'])}) · frame {json.dumps(geometry['frame'], ensure_ascii=False)}")
    for solid in geometry["solids"]:
        print(f"  {solid['part']} · {solid['shape']} · position {solid['position']} · "
              f"size {solid['size']} · turn {solid['turn']}")
    for change in geometry["changes"]:
        print(f"  Kit adjustment: {change}")
    for part in geometry["missing"]:
        print(f"  Warning: {part} was drawn without a solid. Check its collision shape.")


def run(args):
    if not 0.1 <= args.speed <= 100:
        raise ValueError("Use a local folder and a speed from 0.1 to 100")
    folder = args.folder.resolve()
    if (folder / "environment.json").is_symlink():
        raise ValueError("Unexpected symlink: environment.json")
    if not (folder / "environment.json").is_file():
        if (folder / ".pai-env.json").is_file():
            raise ValueError("This is a working folder. Run pai env test here. Use pai env check on the source folder containing environment.json.")
        raise ValueError(f"No environment.json in {folder}. Run pai env check on an environment source folder.")
    try:
        info = data.read(folder / "environment.json")
    except OSError as error:
        raise ValueError(f"Cannot read environment.json in {folder}: {error}") from error
    from . import robot_cli
    kinds = [robot_cli.resolve(args.target).model] if args.target else data.robot_kinds(info)
    if len(kinds) > 1 and (args.write_picture or args.write_physics):
        raise ValueError("Choose --robot NAME for the robot whose opening picture or physics you want to save.")
    reports, errors = [], []
    for kind in kinds:
        try:
            data.require_simulator(info, kind)
            data.preflight(kind)
            if not args.json:
                print(f"Checking {folder.name} with {kind}", flush=True)
            reports.append(_check_robot(args, folder, kind))
        except (OSError, ValueError, LampError) as exc:
            errors.append(f"{kind}: {exc}")
    if errors:
        raise ValueError("\n".join(errors))
    if args.json:
        print(json.dumps(reports[0] if len(reports) == 1 else dict(folder=str(folder), checks=reports)))
    return 0


def _check_robot(args, folder, kind):
    results = []
    failures = []
    try:
        print("Only check environments you trust. This runs the environment’s code in a browser and Python examples "
              "with your permissions. The browser and optional scoring command inherit your environment.",
              file=sys.stderr, flush=True)
        from . import env_render, env_room
        size, cases = _validate(folder, kind)
        if getattr(args, "write_physics", False):
            if not (folder / "physics.json").is_file():
                raise ValueError("--write-physics needs an existing physics.json. Start with pai env new.")
            draft = env_render.check(folder, cases, required=True, exporting=True)
            env_room.export(folder, draft)
            size, cases = _validate(folder, kind)
        if getattr(args, "write_picture", False):
            render = env_render.check(folder, cases, required=True, picture=True)
            size = _picture(folder)
            if not args.json:
                print("Updated picture.jpg from the opening view.")
        else:
            render = env_render.check(folder, cases, required=args.require_render)
        from .env_reach import placement_warnings
        warnings = placement_warnings(cases[0][0].get("physics")) if cases and kind == "lamp" else []
        warnings.extend(env_room.fork_warnings(folder, render))
        if not args.json:
            for warning in warnings:
                print(f"Warning: {warning}")
            print(render["message"], flush=True)
            if "geometry" in render:
                _print_geometry(render["geometry"])
            print(f"{folder.name}: verified {folder / 'picture.jpg'} ({size[0]}×{size[1]} JPEG). {len(cases)} practice variation{'s' if len(cases) != 1 else ''}.")
        for index, (scene, moment, facts, item) in enumerate(cases):
            scores = {}
            for program in ("good", "weak"):
                print(f"Practice {index} · {moment['title']} · {program}.py",
                      file=sys.stderr if args.json else sys.stdout, flush=True)
                goals, record = _play(folder / f"examples/{program}.py", scene, moment, facts, args.speed)
                source, scores[program] = _score(item, goals, record)
            if scores["good"] is None:
                if args.require_score:
                    failures.append(f"Practice {index}: no applicable goals or configured judge")
                message = "Playback complete. Score comparison skipped (no applicable goals or configured judge)."
            else:
                message = f"{source}: good {scores['good']}, weak {scores['weak']}"
                if scores["good"] <= scores["weak"]:
                    failures.append(f"Practice {index}: {message}. good.py must beat weak.py.")
            if not args.json:
                print(message)
            results.append(dict(variation=index, source=source, **scores))
        if failures:
            raise ValueError("\n".join(failures))
    except (OSError, KeyError, TypeError, AttributeError, SyntaxError, ValueError, LampError) as exc:
        raise ValueError(f"{folder}: {exc}") from exc
    return dict(folder=str(folder), kind=kind, picture=size, render=render, results=results, warnings=warnings)
