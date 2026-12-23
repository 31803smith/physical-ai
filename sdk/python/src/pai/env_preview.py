"""Live preview of one explicitly opened, locally authored environment."""
from __future__ import annotations

import html
import json
import os
import re
import tempfile
from pathlib import Path

from . import environments, env_room


def _write(path, content):
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        part = Path(temp) / "part"
        part.write_bytes(content)
        part.replace(path)


# Reviewed bundled rooms whose build(ctx) uses the kit.
KIT_ROOMS = {"comedy-club", "my-home-gym", "shadow-story"}


def _files(folder):
    room = folder / "room" / f"{folder.name}.ts"
    if room.parent.is_symlink():
        raise ValueError("Use a regular room directory.")
    paths = (room, folder / "scene.json", folder / "challenge.json")
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular file at {path.name}")
    extra = room.with_name(f"{folder.name}-crowd.ts"), folder / "physics.json", folder / "environment.json"
    for path in extra:
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Expected a regular file at {path.name}")
    return paths + extra


def _revision(paths):
    def stamp(path):
        if not path.exists():
            return "none"
        s = os.stat(path)
        return f"{s.st_mtime_ns:x}.{s.st_size:x}.{s.st_ino:x}"

    room, scene, job, crowd, physics, meta = map(stamp, paths)
    return [room + "-" + crowd, scene, job, physics + "-" + meta]


def _publish(target, name, paths, revision):
    source, _, _, crowd, physical, metadata = paths
    code = source.read_text(encoding="utf-8")
    info = environments.read(metadata)
    world = environments.read(physical) if physical.is_file() else {}
    if crowd.is_file():
        # One local companion, never an arbitrary path or an imports directory.
        module = f"local-room-{name}-crowd.js"
        code = re.sub(r"""(from\s*['"])\./""" + re.escape(crowd.stem) + r"""(?:\.ts)?(['"])""",
                      lambda m: m[1] + f"./{module}?v={revision[0]}" + m[2], code)
        _write(target / module, crowd.read_bytes())
    _write(target / f"local-room-{name}.js", code.encode())
    _metadata(target, name, info, world, revision)


def _metadata(target, name, info, world, revision, *, compiled=False):
    attrs = {"title": info["title"], "revision": revision[0], "world": revision[3],
             "music": info.get("music", ""), "loose": json.dumps([item["id"] for item in world.get("loose", [])]),
             "palette": json.dumps(dict(env_room.palette(), world=world), allow_nan=False, separators=(",", ":"))}
    if info.get("comedy") is True:
        attrs["comedy"] = "true"
    if compiled:
        attrs["compiled"] = "true"
    tags = " ".join(f'data-{key}="{html.escape(value)}"' for key, value in attrs.items())
    tag = f'<meta name="pai-local-room" content="{name}" {tags}>'
    index = target / "index.html"
    page = re.sub(r'<meta name="pai-local-room" [^>]*>', '', index.read_text(encoding="utf-8"))
    _write(index, page.replace("</head>", tag + "</head>").encode())



def _status(target, name, revision, error=""):
    state = dict(name=name, revision=revision, room=revision[0] if revision else "", world=revision[3] if revision else "", error=error)
    _write(target / "preview.json", json.dumps(state).encode())


def select(folder: Path, name: str, target: Path, *, trusted=False):
    # The selection comes only from the CLI. Never accept a path from the browser.
    _status(target, "", "")
    for old in target.glob("local-room-*.js"):
        old.unlink()
    if not trusted and environments.created(name) != folder.resolve():
        # Supply the kit to the reviewed bundled builder. Never load JS from
        # an unregistered folder, even if it declares comedy in its metadata.
        if name in KIT_ROOMS:
            info = environments.read(folder / "environment.json")
            world = environments.read(folder / "physics.json")
            _metadata(target, name, info, world, [""] * 4, compiled=True)
        return
    paths = _files(folder)
    revision = _revision(paths)
    _publish(target, name, paths, revision)
    _status(target, name, revision)


class Preview:
    """Check file metadata at the simulator's existing 250 ms wakeup, outside the room lock."""

    def __init__(self, target, player):
        self.target = target
        self.player = player
        self.failed = None

    def tick(self):
        state = self.target / "preview.json"
        if not state.is_file():
            return
        try:
            current = environments.read(state)
            name = current.get("name")
            if not isinstance(name, str) or not name or self.player.playing or self.player.file["name"] != name:
                return
            folder = environments.created(name)
            if not folder:
                return
            revision = None
            try:
                paths = _files(folder)
                revision = _revision(paths)
                if revision == current["revision"] and not current["error"]:
                    return
                if current["error"] and self.failed == (name, revision):
                    return
                previous = current["revision"]
                if revision[1:] != previous[1:]:
                    scene, *_ = environments.practice(folder, name, 0, kind=self.player.file.get("robot_kind", "lamp"))
                    with self.player.bridge.lock:
                        if self.player.playing or self.player.file["name"] != name:
                            return
                        self.player.scene(scene)
                if revision[0] != previous[0] or revision[3] != previous[3]:
                    _publish(self.target, name, paths, revision)
                self.failed = None
                _status(self.target, name, revision)
            except (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError, RecursionError) as exc:
                message = f"Check scene.json, challenge.json, physics.json and room/{name}.ts. {exc}"
                if current["error"] != message:
                    _status(self.target, name, current["revision"], message)
                if not isinstance(exc, OSError) and revision:
                    self.failed = (name, revision)
        except (ValueError, OSError, KeyError):
            return  # An editor or a concurrent open can replace files between reads.
