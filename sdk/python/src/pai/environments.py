"""Discover checkout environments or materialize a wheel's pinned public data."""
from __future__ import annotations

import hashlib
import json
import os
import re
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


def catalog():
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


def listing(entry):
    info = entry["info"]
    rule = info.get("scored_by")
    if rule is None:
        scored = info.get("scored", False)
        if "folder" in entry:
            practice = read(entry["folder"] / "challenge.json")["practice"]
            scored = any(bool(item.get("rubric")) for item in practice)
        rule = "judge" if scored else "goals"
    return {**info, "robot": info.get("robot", "lamp"), "scored_by": rule, "scored": rule == "judge"}


def require_simulator(info):
    robot = info.get("robot", "lamp")
    if robot != "lamp":
        raise ValueError(f"{info['name']} needs {robot}. This SDK cannot simulate {robot} yet.")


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


def resolve(name: str):
    index = catalog()
    if not isinstance(name, str) or not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name) or name not in index["entries"]:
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
        _fetch(f"{RAW}/{revision}/environments/{name}/{quote(rel)}", folder / rel, digest)

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(fetch, entry["files"].items()))
    return info, folder


def variations(job):
    """The same zero-based order for the guide, test listing and playback."""
    return [(base["name"], {**base, **patch}) for base in job["practice"]
            for patch in [{}, *base.get("variants", [])]]


def practice(folder: Path, name: str, variation: int):
    scene = read(folder / "scene.json")
    job = read(folder / "challenge.json")
    if scene["name"] != name or scene["scene"] != 1:
        raise ValueError(f"Expected a complete scene for {name}")
    choices = variations(job)
    if not 0 <= variation < len(choices):
        raise ValueError(f"Choose a practice variation from 0 to {len(choices) - 1}")
    base_name, item = choices[variation]
    keys = ("title", "level", "story", "promise", "time", "start", "steps", "goals", "topics", "sealed")
    moment = {k: item[k] for k in keys if k in item}
    moment.update(name="test-" + base_name, lasts=item.get("limit_s") or item["lasts"])
    scene.setdefault("moments", []).append(moment)
    return scene, moment, item.get("facts", job.get("facts", {})), item.get("problem", "")
