"""Live preview of one explicitly opened, locally authored environment."""
from __future__ import annotations

import html
import json
import os
import tempfile
from pathlib import Path

from . import environments


def _write(path, content):
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        part = Path(temp) / "part"
        part.write_bytes(content)
        part.replace(path)


def _files(folder):
    room = folder / "room" / f"{folder.name}.ts"
    if room.parent.is_symlink():
        raise ValueError("Use a regular room directory.")
    paths = (room, folder / "scene.json", folder / "challenge.json")
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular file at {path.name}")
    return paths


def _revision(paths):
    return [f"{s.st_mtime_ns:x}.{s.st_size:x}.{s.st_ino:x}" for s in map(os.stat, paths)]


def _status(target, name, revision, error=""):
    state = dict(name=name, revision=revision, room=revision[0] if revision else "", error=error)
    _write(target / "preview.json", json.dumps(state).encode())


def select(folder: Path, name: str, target: Path, *, trusted=False):
    # The selection comes only from the CLI. Never accept a path from the browser.
    _status(target, "", "")
    for old in target.glob("local-room-*.js"):
        old.unlink()
    if not trusted and environments.created(name) != folder.resolve():
        return
    paths = _files(folder)
    revision = _revision(paths)
    title = html.escape(environments.read(folder / "environment.json")["title"])
    _write(target / f"local-room-{name}.js", paths[0].read_bytes())
    index = target / "index.html"
    tag = f'<meta name="pai-local-room" content="{name}" data-title="{title}" data-revision="{revision[0]}">'
    _write(index, index.read_text(encoding="utf-8").replace("</head>", tag + "</head>").encode())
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
                    scene, *_ = environments.practice(folder, name, 0)
                    with self.player.bridge.lock:
                        if self.player.playing or self.player.file["name"] != name:
                            return
                        self.player.scene(scene)
                if revision[0] != previous[0]:
                    _write(self.target / f"local-room-{name}.js", paths[0].read_bytes())
                    index = self.target / "index.html"
                    page = index.read_text(encoding="utf-8")
                    _write(index, page.replace(f'data-revision="{previous[0]}"',
                                               f'data-revision="{revision[0]}"').encode())
                self.failed = None
                _status(self.target, name, revision)
            except (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError, RecursionError) as exc:
                message = f"Check scene.json, challenge.json and room/{name}.ts. {exc}"
                if current["error"] != message:
                    _status(self.target, name, current["revision"], message)
                if not isinstance(exc, OSError) and revision:
                    self.failed = (name, revision)
        except (ValueError, OSError, KeyError):
            return  # An editor or a concurrent open can replace files between reads.
