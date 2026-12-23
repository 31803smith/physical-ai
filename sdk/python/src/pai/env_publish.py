"""Send an environment you made to the site, and open one that somebody else sent."""
from __future__ import annotations

import hashlib
import http.client
import io
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from . import env_check, env_submit, environments
from .errors import LampError
from .store import client as store

LIMIT, FILES = 20_000_000, 60
GUIDES = {"AGENTS.md", "CLAUDE.md"}
SKIP = {"__pycache__", "node_modules", "venv"}


def pack(folder):
    from .upload_guard import credential_error

    out, left, count = io.BytesIO(), LIMIT, 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(folder.rglob("*")):
            rel = path.relative_to(folder)
            if path.is_dir() or rel.as_posix() in GUIDES or any(p.startswith(".") or p in SKIP for p in rel.parts):
                continue
            with path.open("rb") as stream:
                store.check_upload_file(stream.fileno())
                data = stream.read(left + 1)
            left, count = left - len(data), count + 1
            if left < 0 or count > FILES:
                raise ValueError(f"Keep an environment to {FILES} files and {LIMIT // 1_000_000} MB.")
            if error := credential_error(rel.as_posix(), data):
                raise ValueError(error)
            archive.writestr(rel.as_posix(), data)
    return out.getvalue()


def submit(args, folder):
    """Check the folder, send it, and say where it can be opened. The site checks it again before showing it."""
    folder = folder.resolve()
    name = folder.name
    if not (folder / "environment.json").is_file():
        raise ValueError(f"{folder} has no environment.json. Create an environment with pai env new.")
    try:
        env_check._validate(folder)
        body = pack(folder)
    except (OSError, SyntaxError, KeyError, TypeError) as error:
        raise ValueError(f"Cannot submit {name}: {error}") from error
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        files = [{"path": f.filename, "bytes": f.file_size} for f in archive.infolist()]
    if args.dry_run:
        if args.json:
            print(json.dumps({"environment": name, "files": files}))
        else:
            print(f"{name} is valid. Dry run. Nothing sent.")
            for item in files:
                print(f"  {json.dumps(item['path'])}  {item['bytes']} bytes")
        return 0
    site, token = env_submit.site(), env_submit.credential()
    answer = env_submit.request("POST", f"/api/environments/{name}", token, body)
    link = f"{site}/{name}"
    if args.json:
        print(json.dumps({"environment": name, "url": link, "new": answer.get("new") is True}))
    else:
        print(f"{name} is {'on the site' if answer.get('new') else 'updated'}: {link}\n"
              "Anyone can open it, practise in it and submit a program for a score. "
              f"To take it off the site, run pai env submit {name} --remove.")
    return 0


def remove(args, name):
    if not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name):
        raise ValueError("Give the environment's ID, such as desk-bell.")
    env_submit.request("DELETE", f"/api/environments/{name}", env_submit.credential())
    print(json.dumps({"environment": name, "removed": True}) if args.json else f"{name} is off the site.")
    return 0


def _get(path, most):
    """A public file of the site: no credentials, no redirects. None when there is no such thing."""
    origin = urlsplit(env_submit.site())
    connect = http.client.HTTPSConnection if origin.scheme == "https" else http.client.HTTPConnection
    connection = connect(origin.hostname, origin.port, timeout=45)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        if response.status == 404:
            return None
        if response.status != 200:
            raise http.client.HTTPException()
        data = response.read(most + 1)
        if len(data) > most:
            raise http.client.HTTPException()
        return data
    except (OSError, http.client.HTTPException) as error:
        raise LampError(f"Could not reach {env_submit.site()}. Check your connection and try again.") from error
    finally:
        connection.close()


def published(name):
    """What the site says of an environment somebody sent it, or None."""
    data = _get(f"/api/environments/{name}", 2_000_000)
    try:
        found = json.loads(data) if data is not None else None
    except ValueError:
        return None
    return found if isinstance(found, dict) and found.get("id") == name else None


def _downloads():
    from .sim_background import state_root
    return state_root() / "site-environments"


def from_site(name):
    """Whether the registered environment is a copy the site gave us: it takes programs for a score."""
    return environments.created(name) == (_downloads() / name).resolve()


def _words(value):
    """Somebody else's words, safe to print in a terminal."""
    return "".join(c for c in str(value) if c.isprintable())[:80]


def fetch(name, trust):
    """Bring the site's copy of `name` here if it has one, and register it. False when the site has none.
    Its room is JavaScript and its starter is Python, both somebody else's: the first time needs --trust."""
    if not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name):
        return False
    folder = _downloads() / name
    mine = environments.created(name)
    if mine is not None and mine != folder.resolve():
        return False
    found = published(name)
    if found is None:
        return False
    # The version and the site it came from: a change of either is somebody's new code.
    stamp = hashlib.sha256(f"{env_submit.site()} {found.get('digest')}".encode()).hexdigest()
    mark = _downloads() / f"{name}.version"
    if mine is not None and mark.is_file() and mark.read_text("utf-8") == stamp:
        return True
    if not trust:
        raise ValueError(f"{name} was made by {_words(found.get('author'))} and {'has a new version on' if mine else 'comes from'} {env_submit.site()}. "
                         f"It runs their code on your computer. If you trust it, run pai env open {name} --trust.")
    data = _get(f"/api/environments/{name}/source", LIMIT + 1_000_000)
    if data is None:
        return False
    _downloads().mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=_downloads()) as temp:
        fresh = Path(temp).resolve() / name
        _unpack(data, fresh)
        if folder.exists():
            folder.rename(Path(temp) / "previous")
        shutil.move(fresh, folder)
    environments.remember(folder)
    mark.write_text(stamp, "utf-8")
    return True


def _unpack(data, folder):
    left = LIMIT
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > FILES:
                raise ValueError
            for entry in sorted(entries, key=lambda e: not e.filename.startswith("room/" + folder.name + ".ts")):
                rel = Path(entry.filename)
                # The same list the validator keeps, so nothing lands here that an environment may not have.
                if (rel.is_absolute() or ".." in rel.parts or "\\" in entry.filename or entry.filename != rel.as_posix()
                        or entry.file_size > left or not env_check._allowed(rel, folder)):
                    raise ValueError
                with archive.open(entry) as stream:
                    content = stream.read(left + 1)
                left -= len(content)
                if left < 0:
                    raise ValueError
                (folder / rel).parent.mkdir(parents=True, exist_ok=True)
                (folder / rel).write_bytes(content)
        if environments.read(folder / "environment.json").get("name") != folder.name:
            raise ValueError
    except (ValueError, OSError, RuntimeError, NotImplementedError, zipfile.BadZipFile) as error:
        raise LampError(f"The site sent something that is not the environment {folder.name}. Try again later.") from error
