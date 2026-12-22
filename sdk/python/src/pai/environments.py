"""Discover checkout environments or materialize a wheel's pinned public data."""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import urlopen

INDEX = Path(__file__).with_name("environments.json")
RAW = "https://raw.githubusercontent.com/autonomous-ai/physical-ai"


def read(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return data


def _registrations():
    from .sim_background import state_root
    return state_root() / "created-environments"


def remember(folder: Path):
    """Only new, fork and explicit trust register a directory. A matching name in cwd is never enough."""
    root = _registrations()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = folder.resolve()
    stat = folder.stat()
    with tempfile.TemporaryDirectory(dir=root) as temp:
        record = Path(temp) / "entry"
        record.write_text(json.dumps([str(folder), stat.st_dev, stat.st_ino]), encoding="utf-8")
        record.replace(root / f"{folder.name}.json")


def created(name: str):
    if not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name):
        return None
    try:
        path, device, inode = json.loads((_registrations() / f"{name}.json").read_text(encoding="utf-8"))
        folder = Path(path)
        stat = folder.stat()
        if (folder.name == name and folder.is_absolute() and folder.resolve() == folder
                and (stat.st_dev, stat.st_ino) == (device, inode)):
            return folder
    except (OSError, TypeError, ValueError):
        pass  # A deleted or moved project must not prevent opening other environments.
    return None


def catalog():
    index = _catalog()
    entries = index["entries"]
    for item in sorted(_registrations().glob("*.json")):
        name = item.stem
        if name in entries:
            continue
        folder = created(name)
        if folder is not None and (folder / "environment.json").is_file():
            try:
                info = read(folder / "environment.json")
            except (OSError, ValueError):
                continue
            entries[name] = {"info": info, "folder": folder}
    return index


def _catalog():
    location = os.environ.get("PAI_ENVIRONMENTS")
    if location:
        root = Path(location).expanduser()
        if not root.is_absolute() or not root.is_dir():
            raise ValueError("Set PAI_ENVIRONMENTS to the absolute path of your environments directory.")
    elif INDEX.is_file():
        return read(INDEX)
    else:
        root = Path(__file__).resolve().parents[4] / "environments"
    return {"entries": {p.parent.name: {"info": read(p), "folder": p.parent}
                        for p in sorted(root.glob("*/environment.json"))}}


SIMULATED = ("lamp", "reachy-mini")


def robot_kinds(info):
    """A list supersedes the original scalar. Old folders default to the lamp."""
    kinds = info.get("robots", [info.get("robot", "lamp")])
    if (not isinstance(kinds, list) or not kinds
            or any(not isinstance(k, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", k) for k in kinds)
            or len(kinds) != len(set(kinds))):
        raise ValueError("environment.json needs a nonempty robots list of distinct robot IDs.")
    return kinds


def require_simulator(info, kind=None):
    kinds = robot_kinds(info)
    if kind is None:
        kind = next((k for k in kinds if k in SIMULATED), kinds[0])
    if kind not in kinds:
        raise ValueError(f"{info['name']} does not support {kind}. Choose a robot with --robot NAME. Supported models: {', '.join(kinds)}.")
    if kind not in SIMULATED:
        raise ValueError(f"{info['name']} needs {kind}. This SDK cannot simulate {kind} yet.")
    return kind


def preflight(kind):
    if kind == "reachy-mini":
        from .reachy_body import model_path
        model_path(fetch=True)


def listing(entry):
    info = entry["info"]
    rule = info.get("scored_by")
    if rule is None:
        scored = info.get("scored", False)
        if "folder" in entry:
            practice = read(entry["folder"] / "challenge.json")["practice"]
            scored = any(bool(item.get("rubric")) for item in practice)
        rule = "judge" if scored else "goals"
    kinds = robot_kinds(info)
    return {**info, "robot": kinds[0], "robots": kinds, "scored_by": rule, "scored": rule == "judge"}


def require_physics(info):
    if info.get("physics") != "mujoco" or importlib.util.find_spec("mujoco") is not None:
        return
    title = info.get("title") or info["name"]
    if sys.version_info >= (3, 14):
        version = f"{sys.version_info[0]}.{sys.version_info[1]}"
        raise ValueError(f"{title} needs physics (MuJoCo), which has no build for Python {version} yet. "
                         "Use Python 3.10 to 3.13.")
    raise ValueError(f"{title} needs physics (MuJoCo). Install mujoco==3.3.7 and restart the virtual robot.")


def _fetch(url: str, path: Path, digest: str):
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        part = Path(temp) / "download"
        check = hashlib.sha256()
        try:
            download = urlopen(url, timeout=30)
        except HTTPError as error:
            if error.code != 404:
                raise
            error.close()
            raise ValueError(f"Environment file unavailable at the SDK's pinned revision: {url}") from error
        with download as response, part.open("wb") as out:
            while chunk := response.read(128 * 1024):
                check.update(chunk)
                out.write(chunk)
        if check.hexdigest() != digest:
            raise ValueError(f"Download did not match the installed SDK: {path.name}")
        part.replace(path)


def resolve(name: str, *, retry=None):
    index = catalog()
    if not isinstance(name, str) or not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name) or name not in index["entries"]:
        matches = difflib.get_close_matches(name, index["entries"], n=1, cutoff=0.75) if isinstance(name, str) else []
        if matches:
            raise ValueError(f"Unknown environment {name!r}. Did you mean {matches[0]}?")
        raise ValueError(f"Unknown environment {name!r}. See pai env ls.")
    entry = index["entries"][name]
    info = listing(entry)
    if info["name"] != name:
        raise ValueError(f"Expected environment named {name}")
    require_simulator(info)
    if "folder" in entry:
        return info, entry["folder"]
    revision = index["revision"]
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    folder = cache / "physical-ai" / "environments" / revision / name

    def fetch(item):
        rel, digest = item
        try:
            _fetch(f"{RAW}/{revision}/environments/{name}/{quote(rel)}", folder / rel, digest)
        except OSError as error:
            raise ValueError(f"Could not download {name}. Check your connection and cache folder, then retry {retry or f'pai env open {name}'}.") from error

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(fetch, entry["files"].items()))
    return info, folder


def variations(job):
    """The same zero-based order for the guide, test listing and playback."""
    return [(base["name"], {**base, **patch}) for base in job["practice"]
            for patch in [{}, *base.get("variants", [])]]


def practice(folder: Path, name: str, variation: int, *, kind=None):
    scene = read(folder / "scene.json")
    # The folder owns these switches. Ignore stale settings copied with the scene.
    info = read(folder / "environment.json")
    scene["robot_kind"] = require_simulator(info, kind)
    scene.pop("physics", None)
    scene.pop("comedian_voice", None)
    scene.pop("comedy", None)
    if info.get("comedy") is True:
        scene["comedy"] = True
    scene.pop("music", None)
    if info.get("physics") == "mujoco":
        scene["physics"] = read(folder / "physics.json")
    if info.get("music") == "club":
        scene["music"] = "club"
    job = read(folder / "challenge.json")
    if scene["name"] != name or scene["scene"] != 1:
        raise ValueError(f"Expected a complete scene for {name}")
    choices = variations(job)
    if not 0 <= variation < len(choices):
        if len(choices) == 1:
            raise ValueError("This environment has one practice variation. Omit --variation.")
        if not choices:
            raise ValueError("This environment has no practice variations.")
        raise ValueError(f"Choose a practice variation from 0 to {len(choices) - 1}")
    base_name, item = choices[variation]
    keys = ("title", "level", "story", "promise", "time", "start", "steps", "goals", "topics", "sealed")
    moment = {k: item[k] for k in keys if k in item}
    moment.update(name="test-" + base_name, lasts=item.get("limit_s") or item["lasts"])
    scene.setdefault("moments", []).append(moment)
    return scene, moment, item.get("facts", job.get("facts", {})), item.get("problem", "")
