"""Sign in, validate robot skills and Store packages and publish skills for review."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .store import Report

Run = Callable[[argparse.Namespace], int]


def add(command, verb) -> None:
    command("login", _login, "Sign in to robot.autonomous.ai")
    _store_options(command("logout", _logout, "Sign out on this device"))
    check = verb("check", _check, "check robot skills or Store packages locally")
    check.add_argument("paths", nargs="+", help="skill.toml folders, app.json folders or packed Store .tar files")
    submit = _store_options(verb("publish", _submit, "check, then upload an app for review (it stays unlisted)"))
    submit.add_argument("path", help="Store folder containing app.json or a packed .tar file")
    submit.add_argument("--icon", help="1024 × 1024 PNG (up to 2 MB)")
    submit.add_argument("--cover", help="1600 × 900 PNG (up to 2 MB)")
    submit.add_argument("--title", help="listing title (up to 100 characters)")
    submit.add_argument("--description", help="plain-text description (up to 1000 characters)")
    submit.add_argument("--category", help="Store category slug")


def _store_options(sub: argparse.ArgumentParser) -> argparse.ArgumentParser:
    sub.add_argument("--staging", action="store_true", help="use the staging account and Store services")
    sub.add_argument("--store", help="Store API base URL (PAI_STORE_URL)")
    sub.add_argument("--account", help="sign-in service URL (PAI_ACCOUNT_URL)")
    return sub


def _where(args: argparse.Namespace) -> Any:
    from .store import endpoints

    return endpoints(staging=args.staging, store=args.store, account=args.account)


def _report_lines(report: Any) -> None:
    name = report.folder.name
    for line in report.errors:
        print(f"{name}: error: {line}")
    for line in report.warnings:
        print(f"{name}: warning: {line}")


def _check_path(path: Path) -> tuple[str, Report]:
    """Dispatch only local checks. Publishing always uses the Store validator."""
    from . import skills
    from .store import Report, check, skillcheck

    path = path.absolute()
    robot = (path / "skill.toml").exists()
    store = (path / "app.json").exists()
    if robot and store:
        return "unknown", Report(path, errors=["Found both skill.toml and app.json. Check each package separately."])
    if store or path.is_file():
        return "store", check(path)
    if robot or (path / "SKILL.md").exists():
        try:
            skills.skill_files(path)  # Apply the same folder, link and size limits as deploy.
        except (ValueError, OSError) as error:
            return "robot", Report(path, errors=[str(error)])
        # Like a Store package’s embedded skills, warn if the optional schema checker is absent.
        return "robot", skillcheck.check(path, shape_required=False)
    return "unknown", Report(path, errors=["Expected a folder with skill.toml or app.json, or a Store .tar file."])


def _check(args: argparse.Namespace) -> int:
    from . import cli

    labels = {"robot": "robot skill (skill.toml)", "store": "Store skill (format 2)", "unknown": "unknown format"}
    failed = 0
    for path in args.paths:
        kind, report = _check_path(Path(path))
        if args.json:
            cli._print_json({"path": path, "format": kind, "ok": report.ok,
                             "errors": report.errors, "warnings": report.warnings})
        else:
            _report_lines(report)
            status = "ok" if report.ok else "failed"
            print(f"{report.folder.name}: {status}, {labels[kind]}")
        failed += not report.ok
    return cli.FAILED if failed else cli.OK


def _package_for_upload(path: str, as_json: bool) -> tuple[bytes, str] | None:
    """The bytes to upload and their file name: a folder packed, a tar as it is; either refused
    here, before anything is sent, if the check refuses it."""
    from . import cli
    from .store import check, pack

    report = check(path)
    if as_json:
        cli._print_json({"path": path, "ok": report.ok, "errors": report.errors, "warnings": report.warnings})
    else:
        _report_lines(report)
    if not report.ok:
        print(f"pai: {report.folder.name}: refused by the check, so nothing was sent", file=sys.stderr)
        return None
    if Path(path).is_dir():
        package = pack(path)
        return package.data, f"{package.name}-{package.version}.tar"
    # Check the exact bytes returned for upload, including prepacked skills.
    from .store.app import Report, read_tar
    from .store.client import read_upload_file
    try:
        data = read_upload_file(Path(path))
    except ValueError as error:
        raise cli._Usage(str(error)) from error
    final = Report(Path(path))
    read_tar(data, final)
    if final.errors:
        _report_lines(final)
        return None
    return data, Path(path).name


def _submit(args: argparse.Namespace) -> int:
    from . import cli
    from .store import Store, describe

    upload = _package_for_upload(args.path, args.json)
    if upload is None:
        return cli.FAILED
    data, filename = upload
    from .store.client import read_upload_file
    from .upload_guard import credential_error
    art = {}
    for key, value in (("icon", args.icon), ("cover", args.cover)):
        if value:
            image = Path(value)
            if image.name.lower() == ".env" or image.name.lower().startswith(".env."):
                raise cli._Usage("Choose an image file instead of an environment file.")
            try:
                art[key] = read_upload_file(image)
            except ValueError as error:
                raise cli._Usage(str(error)) from error
            if error := credential_error(image.name, art[key]):
                raise cli._Usage(error)
    from .store.client import kept_token
    where = _where(args)
    token, _ = kept_token(where)
    if not token:
        if not sys.stdin or not sys.stdin.isatty():
            raise cli._Usage("Run pai skill publish in a terminal to sign in or set PAI_STORE_TOKEN.")
        print(f"Sign in to {where.account} to publish to {where.store}", file=sys.stderr)
        email = _typed("Account email: ", "Enter your Store email.")
        account = Store(where=where)
        account.send_code(email)
        token = account.sign_in(email, _typed("Code from your email: ", "Enter the emailed code."))
        from .store import save_token
        save_token(token, where, email)
    store = Store(token, where=where)
    app = store.submit(data, filename=filename, title=args.title, description=args.description, category=args.category, **art)
    if args.json:
        cli._print_json(app)
    else:
        print(describe(app))
        print("Skill sent to the Store for review.")
    return cli.OK


def _typed(prompt: str, without: str) -> str:
    """What the person types at `prompt`. With no one to type (stdin closed, or a script), `without` says what to do."""
    from . import cli

    try:
        print(prompt, end="", file=sys.stderr, flush=True)
        return input().strip()
    except EOFError:
        print(file=sys.stderr)  # the prompt's line is still open
        raise cli._Usage(without) from None


def _login(args: argparse.Namespace) -> int:
    from . import env_submit
    return env_submit.sign_in(args, logout=False)


def _logout(args: argparse.Namespace) -> int:
    from . import env_submit, store
    store.forget_token(_where(args))
    return env_submit.sign_in(args, logout=True)
