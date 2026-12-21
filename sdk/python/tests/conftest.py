"""Fixtures: a fake bridge with some of a robot's topics and services, and a connection to it."""

from __future__ import annotations

import base64
import os
import re
import sys
import time
from typing import Any

import pytest

import pai

# The fakes, from pai.testing, where programs take them too; kept here by these names for what
# loads this file by its path (sdk/guide/tutorials/tests: lamp_bridge, JOINTS, FakeBody, FakeAgent).
from pai.testing import (  # noqa: F401
    ANSWER,
    EVENTS,
    JOINTS,
    LIMITS,
    LIMITS_APP_REACH,
    LIMITS_WITH_REACH,
    PRESENCE,
    STANDING,
    STORE,
    FakeAgent,
    FakeBody,
    FakeBridge,
    FakeRing,
    expression,
)
from pai.testing import lamp_bridge as _lamp_bridge


# GitHub's hosted macOS runner holds a thread up for as long as 2 s (1.903 s seen, 7 Dec; four
# tests failed there in a day on bounds Linux meets). Added to each upper bound on elapsed time,
# and to each timeout something is expected to beat; 0 elsewhere, so Linux keeps the tight bounds.
STALL = 2.0 if sys.platform == "darwin" else 0.0


def lamp_bridge(**options: Any) -> FakeBridge:
    """pai.testing's, quick (fast=True) unless asked otherwise: the tests' own, and the
    tutorials', which load this file by its path."""
    return _lamp_bridge(**{"fast": True, **options})


class FakeApps:
    """The bridge's apps/* services as lamp-bridge gives them (DESIGN, "Deploy"; sdk/bridge/src/
    apps.rs on first/kit-deploy at a23573c398, and at bc96d910ed for restart and finished, #9447):
    apps/deploy {name, entry, files: {path: base64}, restart} keeps a program (a-z, 0-9 and - for
    its name, paths inside its folder, 5 MiB at most; restart "on-failure", unless given, or
    "always") and starts it; apps/start, apps/stop and apps/list answer with each one's {name,
    state, pid, started, restarts, last_exit} (started and each exit's "at" in seconds since 1970),
    apps/remove with {name, removed}, apps/logs with its last 200 lines. A program's output comes
    on the bridge-made event channel apps/<name>/log, a line a message: {"stream": "stdout",
    "stderr" or "bridge", "line", "ts"}, and the bridge says its own lines there (started,
    exited). One that exits 0 is "finished", not started again until apps/start, unless deployed
    with restart "always", which starts it again after any exit."""

    def __init__(self, bridge: FakeBridge, *, keeps_lines: bool = True, starts: str = "runs") -> None:
        self.bridge = bridge
        # "runs"; "exits", as one ending with code 3 at once; "finishes", as one ending with exit 0
        # at once (ask, speak, exit); "fails", as a spawn that failed.
        self.starts = starts
        self.apps: dict[str, dict[str, Any]] = {}
        self.always: dict[str, bool] = {}  # each program's restart: "always" or not
        self.files: dict[str, dict[str, bytes]] = {}
        self.kept: dict[str, list[dict[str, Any]]] = {}
        for verb in ("deploy", "start", "stop", "remove", "list", *(("logs",) if keeps_lines else ())):
            bridge.add_service(f"apps/{verb}", getattr(self, f"_{verb}"))

    def _app(self, request: dict[str, Any]) -> dict[str, Any]:
        name = request.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9-]{1,32}", name):
            raise RuntimeError("name is 1 to 32 of a-z, 0-9 and -")
        if name not in self.apps:
            raise RuntimeError(f"no app {name} is deployed")
        return self.apps[name]

    def _deploy(self, request: dict[str, Any]) -> dict[str, Any]:
        name, entry, files = request["name"], request["entry"], request["files"]
        if not re.fullmatch(r"[a-z0-9-]{1,32}", name):
            raise RuntimeError("name is 1 to 32 of a-z, 0-9 and -")
        if any(path.startswith("/") or ".." in path.split("/") for path in files):
            raise RuntimeError("a path leaves the app's folder")
        decoded = {path: base64.b64decode(data) for path, data in files.items()}
        if sum(len(data) for data in decoded.values()) > 5 * 1024 * 1024:
            raise RuntimeError(f"the files are over {5 * 1024 * 1024} bytes")
        if entry not in decoded:
            raise RuntimeError(f"the entry {entry} is not among the files")
        restart = request.get("restart", "on-failure")
        if restart not in ("always", "on-failure"):
            raise RuntimeError('restart is "always" or "on-failure"')
        self.always[name] = restart == "always"
        if name not in self.apps:  # the bridge makes the program's log channel
            self.bridge.add_topic(f"apps/{name}/log", "json", kind="event")
        self.files[name] = decoded
        self.kept[name] = []  # a program deployed again begins its lines again
        self.apps[name] = {"name": name, "state": "stopped", "pid": None, "started": None, "restarts": 0, "last_exit": None}
        self._run(self.apps[name])
        return dict(self.apps[name])

    def _run(self, app: dict[str, Any]) -> None:
        """Start it, as the bridge's supervisor does, and answer once it has a process, or has
        ended, or failed to start (apps.rs, settled): what the native bridge answers then."""
        if app["state"] == "running":
            return
        if self.starts == "fails":
            error = "No such file or directory (os error 2)"
            self.say(app["name"], f"could not start: {error}", "bridge")
            self.say(app["name"], "restarting in 1 s", "bridge")
            app.update(state="restarting", pid=None, started=None, last_exit={"error": error, "at": time.time()})
            return
        app.update(state="running", pid=4242, started=time.time())
        self.say(app["name"], "started, pid 4242", "bridge")
        if self.starts == "exits":
            self.say(app["name"], "ending with code 3", "stderr")
            self.say(app["name"], "exited with code 3", "bridge")
            self.say(app["name"], "restarting in 1 s", "bridge")
            app.update(state="restarting", pid=None, restarts=app["restarts"] + 1, last_exit={"code": 3, "signal": None, "at": time.time()})
        elif self.starts == "finishes":
            self.say(app["name"], "done for today")
            self.say(app["name"], "exited with code 0", "bridge")
            app.update(pid=None, last_exit={"code": 0, "signal": None, "at": time.time()})
            if self.always[app["name"]]:
                self.say(app["name"], "restarting in 1 s", "bridge")
                app.update(state="restarting", restarts=app["restarts"] + 1)
            else:  # its work done: kept so, and not started again until apps/start
                self.say(app["name"], "finished (exit 0): not started again until apps/start", "bridge")
                app.update(state="finished")

    def _start(self, request: dict[str, Any]) -> dict[str, Any]:
        app = self._app(request)
        self._run(app)
        return dict(app)

    def say(self, name: str, line: str, stream: str = "stdout") -> None:
        """A line from the running program (or the bridge's own about it), kept and sent on its
        log channel."""
        said = {"line": line, "stream": stream, "ts": time.time()}
        self.kept.setdefault(name, []).append(said)
        del self.kept[name][:-200]
        self.bridge.emit(f"apps/{name}/log", said)

    def _stop(self, request: dict[str, Any]) -> dict[str, Any]:
        app = self._app(request)
        if app["state"] == "running":
            self.say(app["name"], "ended by signal 15", "bridge")
            app.update(state="stopped", pid=None, last_exit={"code": None, "signal": 15, "at": time.time()})
        return dict(app)

    def _remove(self, request: dict[str, Any]) -> dict[str, Any]:
        app = self._app(request)
        del self.apps[app["name"]], self.files[app["name"]], self.kept[app["name"]]
        self.bridge.remove_topic(f"apps/{app['name']}/log")
        return {"name": app["name"], "removed": True}

    def _list(self, request: dict[str, Any]) -> list[dict[str, Any]]:
        return [dict(app) for app in self.apps.values()]

    def _logs(self, request: dict[str, Any]) -> dict[str, Any]:
        app = self._app(request)
        return {"lines": list(self.kept[app["name"]])}


@pytest.fixture(autouse=True)
def no_default_lamp(monkeypatch, tmp_path):
    """Each test begins as a fresh program does: no default connection, no moves sent, no light
    asked for, and no file of its own (whatever ran pytest), so its moves are named "move"."""
    # Never discover the developer's running simulator or saved robot during a test.
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("PAI_HOME", str(tmp_path / "pai-config"))
    monkeypatch.delenv("PAI_ROBOT_ID", raising=False)
    monkeypatch.delenv("PAI_ROBOT_MODEL", raising=False)
    pai._default = None
    monkeypatch.setattr(pai.client, "_move_names", set())
    # This process's run as a fresh program has it, its nonce known to the tests, its lights
    # counted from 1 (pai.client._Process: kept for each process, found by its pid).
    monkeypatch.setitem(pai.client._processes, os.getpid(), pai.client._Process(os.getpid(), "a1b2c3"))
    monkeypatch.setattr(sys, "argv", ["", *sys.argv[1:]])
    monkeypatch.delenv("PAI_APP", raising=False)
    monkeypatch.delenv("LAMP_APP", raising=False)  # not a program deployed on the robot
    for each in ("TMUX", "SSH_CONNECTION", "SSH_TTY"):  # a shell of its own, never under tmux or SSH
        monkeypatch.delenv(each, raising=False)
    yield
    pai.close()
    pai._default = None


@pytest.fixture
def bridge():
    bridge = lamp_bridge()
    yield bridge
    bridge.close()
    assert bridge.violations == []


@pytest.fixture
def conn(bridge):
    """A connection to the fake bridge; the first one open, so the module's default too."""
    with pai.connect("127.0.0.1", bridge.port, timeout=3) as conn:
        yield conn


@pytest.fixture
def club_folder(tmp_path):
    """Use the full catalog when present, or a small physical stage in an SDK-only checkout."""
    import json
    from pathlib import Path
    from pai import sim_files

    folder = Path(__file__).resolve().parents[3] / "environments/dj-club"
    if folder.is_dir():
        return folder
    folder = tmp_path / "dj-club"
    folder.mkdir()

    def write(filename, value):
        (folder / filename).write_text(json.dumps(value), encoding="utf-8")

    write("environment.json", dict(name="dj-club", physics="mujoco", music="club"))
    write("scene.json", dict(sim_files.catalog()["open-office"], name="dj-club", moments=[]))
    write("physics.json", dict(lamp=dict(position=[-.42, 0, -.1], quaternion=[0, 0, 0, 1]), solids=[
        dict(id="floor", shape="box", size=[6, .04, 6], position=[0, -1.17, 0]),
        dict(id="booth", shape="box", size=[2.5, .04, .8], position=[-.3, -.02, -.06]),
    ], loose=[dict(id="cup", shape="cylinder", size=[.082, .115, .082],
                   position=[-.56, .0575, -.16], mass=.15)]))
    steps = [dict(at=1.5, do="event", topic="music/now", message=dict(state="stopped", next_cue=1))]
    crate = [dict(title="First", bpm=120, length_s=30, drops_at_s=[12])]
    write("challenge.json", dict(room="dj-club", practice=[
        dict(name="set", title="Practice", lasts=202, steps=steps, facts=dict(crate=crate))]))
    return folder


def registered(address):
    """Give each test bridge a stable CLI name without probing it before the test."""
    from pai import robots
    with robots.registry() as db:
        for name, item in db["robots"].items():
            if item.get("host") == address:
                return name
        return robots.add(db, "lamp", host=address)
