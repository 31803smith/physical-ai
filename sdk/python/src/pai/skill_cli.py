"""Deploy, list and remove robot skills."""

from __future__ import annotations

import argparse
import base64
import time
from collections.abc import Callable
from typing import Any

from . import skills
from .errors import LampError

Run = Callable[[argparse.Namespace], int]


def add(command: Callable[[str, Run, str], argparse.ArgumentParser], common: argparse.ArgumentParser) -> Callable:
    """Add `pai skill` and its verbs to pai: ``command`` is pai's own maker of a command, and
    ``common`` gives each verb --robot and --json, as every command has them."""
    from .cli import _seconds

    skill = command("skill", _which, "Deploy, list and remove robot skills or check and publish a Skill Store package")
    verbs = skill.add_subparsers(dest="verb", required=True, metavar="verb")

    def verb(name: str, run: Run, text: str) -> argparse.ArgumentParser:
        sub = verbs.add_parser(name, parents=[common], help=text, description=text)
        sub.set_defaults(run=run)
        return sub

    folder = "folder named after the skill, containing skill.toml and SKILL.md"
    within = "seconds to wait for the robot after upload (default 60)"
    push = verb("deploy", _push, "put a skill folder on the robot, where it runs on its own, and stays when the PhysicalAI SDK is turned off")
    push.add_argument("folder", help=folder)
    push.add_argument("--timeout", type=_seconds, default=60.0, help=within)
    verb("ls", _ls, "List installed skills")
    rm = verb("rm", _rm, "take a skill pushed with the PhysicalAI SDK off the robot")
    rm.add_argument("name", help="skill name from pai skill ls")
    return verb


def _which(args: argparse.Namespace) -> int:
    from .cli import _Usage

    raise _Usage("Run pai skill --help to see the available commands.")


def _read(folder: str) -> tuple[str, dict[str, str]]:
    """A skill folder's name and files, read once, here, before anything connects: what is
    checked is what is sent. What the robot would not take is usage (exit 2)."""
    from .cli import _Usage

    try:
        name, files, _ = skills.skill_files(folder)
    except (OSError, ValueError) as error:
        raise _Usage(str(error)) from None
    return name, files


def _loading_hint(lamp: Any, files: dict[str, str], deadline: float) -> str:
    """A push acknowledges storage before the service reloads. Only poll the read-only list."""
    try:
        import tomllib
    except ImportError:  # Python 3.10
        import tomli as tomllib
    try:
        tool = tomllib.loads(base64.b64decode(files["skill.toml"]).decode()).get("tool")
    except (KeyError, ValueError):
        return ""
    if not isinstance(tool, str) or not tool:
        return ""
    try:
        if "skills/tools" in lamp.services():
            while (remaining := deadline - time.monotonic()) > 0:
                reply = lamp.call("skills/tools", timeout=remaining)
                tools = reply.get("tools") if isinstance(reply, dict) else None
                if not isinstance(tools, list):
                    break
                if any(isinstance(item, dict) and item.get("name") == tool for item in tools):
                    return ""
                time.sleep(min(0.25, max(0, deadline - time.monotonic())))
    except LampError:
        pass  # A failed readiness check must not imply the write failed.
    return f"Wait until pai service call skills/tools lists {tool} before calling it."


def _push(args: argparse.Namespace) -> int:
    from . import cli

    name, files = _read(args.folder)
    with cli._connect(args) as lamp:
        deadline = time.monotonic() + min(args.timeout, 5.0)
        answer = skills._send(lamp, "skills/push", {"name": name, "files": files}, args.timeout, upload=True)
        skill = skills._part(answer, "skills/push", "skill", dict)
        hint = answer.get("said")
        if not hint and skill.get("on") is True:
            hint = _loading_hint(lamp, files, deadline)
    if args.json:
        cli._print_json(answer)
        return cli.OK
    held = skill.get("held")
    state = "on" if skill.get("on") is True else f"off: {held}" if isinstance(held, str) and held else "off"
    named = " ".join(cli._cell(part) for part in (skill.get("name") or name, skill.get("version")) if part)
    print(f"deployed {named} ({state})")
    shown = skill.get("shown")
    shown = [each for each in shown if isinstance(each, str) and each] if isinstance(shown, list) else []
    if shown:
        print("  it " + "; ".join(shown))
    if hint:
        print("  " + cli._cell(hint))
    return cli.OK


def _ls(args: argparse.Namespace) -> int:
    from . import cli

    with cli._connect(args) as lamp:
        found = skills.list_skills(lamp=lamp)
    if args.json:
        cli._print_json(found)
        return cli.OK
    if not found:
        print("No deployed skills. Run pai skill deploy FOLDER to install one. Built-in skills are omitted.")
        return cli.OK
    now = cli._now()  # pushed_at_unix_ms is by the robot's clock: close to this one
    columns = ("name", "version", "on", "function", "pushed")
    rows = [
        [
            cli._cell(each.get("name")),
            cli._cell(each.get("version")),
            "yes" if each.get("on") is True else "no",
            cli._cell(each.get("tool")),
            _pushed(each, now),
        ]
        for each in found
        if isinstance(each, dict)
    ]
    widths = [max([len(column), *(len(row[at]) for row in rows)]) for at, column in enumerate(columns)]
    for row in [list(columns), *rows]:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())
    # One the robot does not load now (another skill took its function first, say): why, in
    # the robot's words, under the table.
    for each in found:
        loads = each.get("loads") if isinstance(each, dict) else None
        if isinstance(loads, str) and loads:
            print(f"{cli._cell(each.get('name'))}: not loaded: {loads}")
    print("Only deployed skills are listed. Built-in skills are omitted.")
    return cli.OK


def _pushed(skill: dict[str, Any], now: float) -> str:
    """When a skill was pushed, as a person says it: 3 min ago."""
    from . import cli

    at = skill.get("pushed_at_unix_ms")
    if isinstance(at, (int, float)) and not isinstance(at, bool):
        return f"{cli._ago(now - at / 1000)} ago"
    return cli._cell(skill.get("pushed_at"))


def _rm(args: argparse.Namespace) -> int:
    from . import cli

    skills._check_name(args.name)  # ValueError: usage (exit 2), before anything connects
    with cli._connect(args) as lamp:
        answer = skills._send(lamp, "skills/remove", {"name": args.name}, 30.0)
    if not answer["ok"]:
        return cli._fail(cli.FAILED, skills._why(answer, "skills/remove"), args.json)
    cli._print_json(answer) if args.json else print(f"removed {args.name}")
    return cli.OK
