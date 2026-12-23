"""Submit the current environment program and wait for its official score."""
from __future__ import annotations

import getpass
import http.client
import io
import json
import os
import re
import sys
import time
import webbrowser
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from .errors import LampError
from .store import client as store

DEFAULT_SITE = "https://robot.autonomous.ai"
LIMIT = 5_000_000


def site():
    """Production or an explicit loopback address. Never send a site token elsewhere."""
    url = os.environ.get("PAI_SITE_URL") or DEFAULT_SITE
    if url in (DEFAULT_SITE, DEFAULT_SITE + "/"):
        return DEFAULT_SITE
    if re.fullmatch(r"https?://(?:localhost|127[.]0[.]0[.]1|\[::1\])(?::[1-9][0-9]{0,4})?/?", url):
        parsed = urlsplit(url)
        if parsed.port is None or parsed.port <= 65535:
            return url.rstrip("/")
    raise ValueError("PAI_SITE_URL must be https://robot.autonomous.ai or a loopback URL such as http://127.0.0.1:8800")


def site_account():
    # Separate the two credentials even if a custom Store uses the same origin.
    origin = site()
    return store.Endpoints(account="site:" + origin, store=origin)


def register(subparsers):
    submit = subparsers.add_parser(
        "submit", help="submit a program for a score, or an environment you made",
        description="To submit a program, run pai env submit --dry-run in the working folder to review the files "
                    "and remove secrets. Run pai login and pai env submit. To submit an environment you made, "
                    "give its source folder: pai env submit environments/my-room. Only you see it until the site's team approves it. "
                    "The default is https://robot.autonomous.ai. For local testing only, set PAI_SITE_URL "
                    "to a loopback URL before signing in. "
                    "A program includes main.py and supporting files (up to 60 files and 5 MB) and returns a run "
                    "link, score, reasons and rank. An environment is up to 60 files and 20 MB.",
    )
    submit.add_argument("--dry-run", action="store_true",
                        help="show the exact files and sizes without signing in or uploading")
    submit.add_argument("folder", nargs="?", help="source folder of an environment you made (it contains environment.json)")
    submit.add_argument("--remove", action="store_true", help="take an environment you submitted off the site, by its ID")
    submit.set_defaults(run=run)


class Trouble(LampError):
    """A status request the network or the site failed (never a 401 or a refusal): safe to ask again."""


# How long a waiting pai keeps asking again after its status requests fail, and the pause between tries.
RETRY_FOR = 120
RETRY_PAUSES = (1, 2, 4, 8, 15)


def request(method, path, token, body=None):
    # Never follow redirects with credentials or program bytes.
    headers = {"Authorization": f"Bearer {token}"}
    if body is not None:
        headers["Content-Type"] = "application/zip"
    origin = urlsplit(site())
    connect = http.client.HTTPSConnection if origin.scheme == "https" else http.client.HTTPConnection
    connection = connect(origin.hostname, origin.port, timeout=45)
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        if response.status == 401 and path.startswith("/api/environments"):
            raise LampError("Your sign-in expired. Run pai login, then retry.")
        if response.status == 401 and path.startswith("/api/submit"):
            raise LampError("Your sign-in expired. Run pai login, then retry pai env submit." if method == "POST"
                            else "Your sign-in expired. Run pai login and open the run link above.")
        if response.status >= 500:
            raise http.client.HTTPException()
        data = response.read(1_000_000)
        if not 200 <= response.status < 300:
            # A refusal, even one whose page is not JSON (a proxy's own 404): said once, never asked again.
            try:
                result = json.loads(data)
            except ValueError:
                result = None
            if response.status == 401:
                raise LampError("Run pai login and paste a new code.")
            message = (result.get("error") or result.get("detail")) if isinstance(result, dict) else None
            raise LampError(str(message or f"Site returned HTTP {response.status}").replace("pai login --site", "pai login"))
        result = json.loads(data)
        if not isinstance(result, dict):
            raise ValueError
        return result
    except (OSError, http.client.HTTPException, ValueError) as error:
        why = "The site took too long to reply." if isinstance(error, TimeoutError) else f"Could not reach {site()}."
        if method == "POST" and path.startswith("/api/submit"):
            if isinstance(error, ConnectionRefusedError):
                raise LampError(f"{why} Check the site address and retry pai env submit.") from error
            raise LampError(f"{why} Check your runs on the site before submitting again.") from error
        if method == "GET" and path.startswith("/api/submit/"):
            raise Trouble(f"{why} Open the run link above to check your score later.") from error
        raise LampError(f"{why} Check your connection and try again.") from error
    finally:
        connection.close()


def status(environment, run_id, token, link):
    """The run's status. A request that fails on the network or at the site (never a sign-in or a refusal) is asked
    again with a growing pause for up to RETRY_FOR seconds of trouble: the run goes on without us. Only GET: the
    POST that submits is never repeated, it may have started a run."""
    since = None
    tries = 0
    while True:
        try:
            return request("GET", f"/api/submit/{environment}/{run_id}", token)
        except Trouble:
            now = time.monotonic()
            if since is None:
                since = now
                print("Connection lost; your run goes on. Trying again…", file=sys.stderr, flush=True)
            if now - since >= RETRY_FOR:
                raise LampError(f"Could not reach {site()} for {RETRY_FOR // 60} minutes. Your run goes on: "
                                f"open {link} to check your score later.") from None
            time.sleep(RETRY_PAUSES[min(tries, len(RETRY_PAUSES) - 1)])
            tries += 1


def signed_in():
    """The saved sign-in to the site, or None."""
    token, _ = store.saved_token(site_account())
    return token if token and re.fullmatch("[A-Za-z0-9_-]{43}", token) else None


def credential():
    token = signed_in()
    if token is None:
        raise LampError("Run pai login, then retry pai env submit.")
    return token


def sign_in(args, logout):
    where = site_account()
    try:
        if logout:
            result, message = {"signed_out": True}, f"Signed out of {site()}"
            if store.saved_token(where)[0] is not None:
                try:
                    request("DELETE", "/api/cli/token", credential())
                except (LampError, OSError):
                    result["revocation_confirmed"] = False
                    message = f"Signed out on this device. Could not confirm revocation at {site()}."
                finally:
                    store.forget_token(where)
        else:
            url = f"{site()}/auth/cli"
            print(f"Get your one-time code at {url}", file=sys.stderr, flush=True)
            if sys.stdin is None:
                raise EOFError
            if sys.stdin.isatty():
                try:
                    webbrowser.open(url)
                except (OSError, webbrowser.Error):
                    pass  # The link also works in a browser on another device.
                code = getpass.getpass("Paste the code here: ").strip()
            else:
                # Windows getpass reads the console even when stdin is a pipe.
                code = sys.stdin.readline(64).strip()
            if not re.fullmatch("[A-Za-z0-9_-]{20}", code):
                raise ValueError("Paste the code from the sign-in page.")
            answer = request("POST", "/api/cli/token", code)
            token = answer.get("token")
            if (not isinstance(token, str) or not re.fullmatch("[A-Za-z0-9_-]{43}", token)
                    or not isinstance(answer.get("handle"), str) or not answer["handle"].strip()):
                raise LampError("Invalid site sign-in response. Run pai login again.")
            store.save_token(token, where, email="@" + answer["handle"])
            result = {"signed_in": True, "handle": answer["handle"]}
            message = f"Signed in as @{answer['handle']} on {site()}"
    except (OSError, EOFError, KeyError) as error:
        raise LampError("Could not finish sign-in. Check your terminal and PAI_HOME.") from error
    print(json.dumps(result) if args.json else message)
    return 0


def pack(root):
    from .upload_guard import credential_error

    out = io.BytesIO()
    left, count = LIMIT, 0
    if not (root / "main.py").is_file():
        raise ValueError("This program needs a main.py file.")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for here, dirs, files in os.walk(root, onerror=raise_error):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"__pycache__", "venv", "node_modules"}]
            if Path(here) != root and (".pai-env.json" in files or {"environment.json", "challenge.json"}.issubset(files)):
                raise ValueError(f"Move the nested environment {Path(here).relative_to(root)} out of this working folder before submitting.")
            if Path(here) == root and "runs" in dirs:
                dirs.remove("runs")
            for name in dirs + files:
                if not name.startswith(".") and (Path(here) / name).is_symlink():
                    raise ValueError("Remove symbolic links from the program before submitting.")
            for name in sorted(files):
                if name.startswith(".") or name.endswith((".pyc", ".pyo")):
                    continue
                file = Path(here) / name
                if file.parent == root and name in {"PROBLEM.md", "AGENTS.md", "CLAUDE.md", "TOPICS.md"}:
                    continue
                if (not file.is_file() or name.lower().endswith((".pem", ".key", ".token", ".env", ".p12"))
                        or name.lower() in {"credentials.json", "id_rsa", "id_ed25519"}):
                    raise ValueError(f"Move {name} out of the program before submitting.")
                count += 1
                with file.open("rb") as stream:
                    store.check_upload_file(stream.fileno())
                    data = stream.read(left + 1)
                left -= len(data)
                if left < 0 or count > 60:
                    raise ValueError("Move extra files out of this folder, then retry pai env submit with at most 60 files and 5 MB.")
                relative = file.relative_to(root).as_posix()
                if error := credential_error(relative, data):
                    raise ValueError(error)
                archive.writestr(relative, data)
    return out.getvalue()


# `pai env submit` exits 4 when the run is kept without a score (1 is a failed run, 130 a Ctrl-C; cli.KEPT).
KEPT = 4


def raise_error(error):
    raise error


def run(args):
    root = Path.cwd()
    folder = getattr(args, "folder", None)
    if getattr(args, "remove", False):
        from . import env_publish
        if not folder:
            raise ValueError("Name the environment to remove: pai env submit my-room --remove.")
        return env_publish.remove(args, Path(folder).name)
    if folder or ((root / "environment.json").is_file() and not (root / ".pai-env.json").is_file()):
        from . import env_publish
        return env_publish.submit(args, Path(folder or root))
    marker = root / ".pai-env.json"
    try:
        if marker.is_symlink():
            raise ValueError
        project = json.loads(marker.read_text("utf-8"))
        environment = project["name"]
        if not re.fullmatch("[a-z0-9][a-z0-9-]{0,63}", environment):
            raise ValueError
    except (OSError, ValueError, TypeError, KeyError):
        raise ValueError("Run pai env submit in the folder created by pai env open.") from None
    if getattr(args, "target", None):
        from . import robot_cli
        selected = robot_cli.project_robot(project, args.target)
        if selected.model != project.get("kind", "lamp"):
            raise ValueError(f"Reopen {environment} with --robot {selected.name} before submitting.")
    kind = project.get("kind", "lamp")
    from . import environments
    source = environments.created(environment)
    entry = environments.catalog()["entries"].get(environment)
    if not entry:
        raise LampError(f"{environment} is practice only and does not accept submissions.")
    if not environments.listing(entry).get("scored"):
        # Scored by its goals once it is on the site: an environment somebody made.
        from . import env_publish
        if env_publish.published(environment) is None:
            raise LampError(f"{environment} is not on {site()} yet. Submit the environment first: pai env submit {source}"
                            if source is not None else f"{environment} is practice only and does not accept submissions.")
    if kind not in ("lamp", "reachy-mini") or kind not in environments.listing(entry)["robots"]:
        raise LampError(f"Choose a supported robot with pai env open {environment} --robot NAME.")
    suffix = "&kind=reachy-mini" if kind == "reachy-mini" else ""
    try:
        dry = getattr(args, "dry_run", False)
        if not dry:
            destination = site()
            token = credential()
        body = pack(root)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            files = [{"path": f.filename, "bytes": f.file_size} for f in archive.infolist()]
        if dry and getattr(args, "json", False):
            print(json.dumps({"environment": environment, "files": files}))
            return 0
        output = sys.stdout if dry else sys.stderr
        print("Dry run. Nothing sent." if dry else f"Uploading to {destination} for {environment}", file=output)
        for item in files:
            print(f"  {json.dumps(item['path'])}  {item['bytes']} bytes", file=output)
        output.flush()
        if dry:
            return 0
    except OSError as error:
        raise LampError("Could not read the program or site sign-in.") from error
    try:
        answer = request("POST", f"/api/submit?environment={environment}{suffix}", token, body)
    except KeyboardInterrupt:
        print("Submission interrupted. Check your runs on the site before submitting again.", file=sys.stderr)
        return 130
    run_id = answer.get("run_id")
    if not isinstance(run_id, str) or not re.fullmatch("[a-zA-Z0-9_-]{1,64}", run_id):
        raise LampError("No run ID received. Check your runs on the site before submitting again.")
    link = f"{site()}/{environment}/{run_id}"
    print(link, file=sys.stderr, flush=True)
    if not getattr(args, "json", False):
        print("The run plays on the site and takes a few minutes.", file=sys.stderr, flush=True)
    started = time.monotonic()
    next_notice = 30
    previous = None
    try:
        while answer.get("status") == "running":
            elapsed = int(time.monotonic() - started)
            if elapsed >= 1800:
                raise LampError(f"Still waiting. Check {link} for the result.")
            if not getattr(args, "json", False):
                progress = answer.get("progress")
                if progress and progress != previous and elapsed < next_notice:
                    print(progress, file=sys.stderr, flush=True)
                previous = progress
                if elapsed >= next_notice:
                    label = progress or "Waiting for the score"
                    print(f"{label} ({elapsed // 60}:{elapsed % 60:02d}). "
                          "Ctrl-C stops waiting and leaves the run on the site.", file=sys.stderr, flush=True)
                    next_notice = elapsed + 60
            time.sleep(2)
            answer = status(environment, run_id, token, link)
    except KeyboardInterrupt:
        print(f"Stopped waiting. Find the result at {link}", file=sys.stderr)
        return 130
    ok = answer.get("status") == "done" and answer.get("score") is not None
    # The site says so when the program played and is kept but the judge gave no score: not a failed run.
    kept = not ok and answer.get("kept") is True
    if getattr(args, "json", False):
        print(json.dumps(answer))
    elif ok:
        print(f"Score {answer['score']}")
        for reason in answer.get("reasons") or []:
            print(f"  {reason}")
        print(f"Rank {answer['rank'] if answer.get('rank') is not None else 'pending'}")
    elif kept:
        print(f"Your run is kept, with no score yet: the judge did not answer. Its page: {link}", file=sys.stderr)
    else:
        raise LampError(f"{answer.get('error') or 'The run ended without a score.'}\nOpen {link} to see what happened.")
    return 0 if ok else KEPT if kept else 1
