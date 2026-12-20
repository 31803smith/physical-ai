"""Exercise Mirror in a fresh headless Chrome profile. No browser extension or Node install needed."""
from __future__ import annotations

from contextlib import closing, contextmanager
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
from urllib.parse import urlsplit

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from . import env_cli, sim_scenes, sim_services, testing

DRAW_TIMEOUT = 45


def _chrome():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        if found := shutil.which(name):
            return found
    for root in (Path("/Applications"), Path.home() / "Applications"):
        for name in ("Google Chrome", "Chromium", "Microsoft Edge"):
            candidate = root / f"{name}.app/Contents/MacOS/{name}"
            if candidate.is_file():
                return str(candidate)
    for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if root := os.environ.get(key):
            for name in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
                candidate = Path(root) / name
                if candidate.is_file():
                    return str(candidate)
    return None


def _page(profile, proc):
    deadline = time.monotonic() + 15
    while proc.poll() is None and time.monotonic() < deadline:
        try:
            port = int((profile / "DevToolsActivePort").read_text().splitlines()[0])
            with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=2)) as conn:
                conn.request("GET", "/json/list")
                for tab in json.loads(conn.getresponse().read()):
                    if tab.get("type") == "page":
                        return tab["webSocketDebuggerUrl"]
        except (OSError, http.client.HTTPException, ValueError, IndexError):
            pass
        time.sleep(0.1)
    raise ValueError("Chrome did not start. Check that headless Chrome can run on this machine.")


@contextmanager
def _browser(binary, profile):
    args = [binary, "--headless", "--disable-extensions", "--disable-component-update", "--disable-default-apps",
            "--use-mock-keychain", "--password-store=basic", "--enable-automation", "--no-first-run",
            "--no-default-browser-check", "--disable-background-networking",
            "--enable-unsafe-swiftshader", "--window-size=1280,800", "--remote-debugging-port=0",
            f"--user-data-dir={profile}", "about:blank"]
    proc = subprocess.Popen(args, cwd=profile.parent, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        with connect(_page(profile, proc), proxy=None, open_timeout=5, close_timeout=1) as socket:
            yield socket
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


_ERRORS = """
window.addEventListener('error', e => { window.paiDrawError ||= e.message + ' at line ' + e.lineno; });
window.addEventListener('unhandledrejection', e => { window.paiDrawError ||= String(e.reason); });
"""
_STATE = """(() => {
  const canvas = document.querySelector('.pg-room-canvas');
  const error = document.querySelector('.viewer-error, .pg-room-state.is-failed');
  return {error: window.paiDrawError || error?.textContent, place: canvas?.dataset.place, drawn: canvas?.dataset.drawn,
          loading: !!document.querySelector('.pg-room-loading'),
          people: (canvas?.dataset.people || '').split(' ').filter(Boolean).map(s => s.split('@')[0])};
})()"""


def _event(method, params):
    if method == "Runtime.exceptionThrown":
        detail = params["exceptionDetails"]
        reason = detail.get("exception", {}).get("description") or detail["text"]
        raise ValueError(f"line {detail['lineNumber'] + 1}: {reason[:400]}")
    if method == "Runtime.consoleAPICalled":
        parts = [str(a.get("description", a.get("value", ""))) for a in params["args"]]
        if params["type"] == "error" or (parts and parts[0].startswith("Could not load")):
            raise ValueError(" ".join(parts)[:400])
    if method == "Network.responseReceived":
        response = params["response"]
        path = urlsplit(response["url"]).path
        if response["status"] >= 400 and path != "/favicon.ico":
            raise ValueError(f"{path}: HTTP {response['status']}")


def _call(socket, method, **params):
    # Exactly one command outstanding. Drain page errors through each reply.
    socket.send(json.dumps(dict(id=1, method=method, params=params)))
    deadline = time.monotonic() + 15
    while True:
        item = json.loads(socket.recv(timeout=max(0, deadline - time.monotonic())))
        if item.get("id") == 1:
            if "error" in item:
                raise ValueError(item["error"]["message"])
            return item["result"]
        _event(item.get("method"), item.get("params", {}))


def _wait(socket, name, expected):
    deadline = time.monotonic() + DRAW_TIMEOUT
    empty_since = None
    ready = False
    while time.monotonic() < deadline:
        reply = _call(socket, "Runtime.evaluate", expression=_STATE, returnByValue=True)
        state = reply["result"].get("value") or {}
        if state.get("error"):
            raise ValueError(state["error"][:400])
        drawn = state.get("place") == name == state.get("drawn") and not state.get("loading")
        if not state.get("drawn") and state.get("place") == name:
            empty_since = empty_since or time.monotonic()
            if time.monotonic() - empty_since > 2:
                raise ValueError("build(ctx) returned no visible room mesh. Check root, geometry and materials.")
        missing = expected.difference(state.get("people", []))
        if drawn and not missing:
            if ready:
                return
            ready = True
        else:
            ready = False
        time.sleep(0.2)
    if not drawn:
        raise ValueError("Mirror did not draw the room. Check build(ctx), visible geometry and WebGL.")
    raise ValueError("scene.json and challenge.json: missing people in Mirror: " + ", ".join(sorted(missing)))


def _draw(socket, bridge, cases, name):
    if not any(channel["topic"] == "sim/facts" for channel in bridge.channels.values()):
        bridge.add_topic("sim/facts", kind="latest")
    player = sim_scenes.Player(bridge, lambda *_: None)
    player.scene(cases[0][0])
    for domain in ("Runtime", "Network", "Page"):
        _call(socket, domain + ".enable")
    _call(socket, "Page.addScriptToEvaluateOnNewDocument", source=_ERRORS)
    _call(socket, "Page.navigate", url=f"http://127.0.0.1:{bridge.port}/?environment={name}&checkRoom=1")
    seen = {p["id"] for p in player.stage()["people"]}
    _wait(socket, name, seen)
    # Visit the first appearance of each guest, including people who start away.
    # The simulator clock is manual so a slow GPU cannot miss an arrival.
    for scene, moment, facts, _ in cases:
        player.scene(scene)
        bridge.emit("sim/facts", facts, keep=True)
        player.play({"moment": moment["name"]})
        times = {0, *(step["at"] for step in moment.get("steps", []) if step.get("do") == "walk" and step["to"] != "away")}
        start = player.last
        for at in sorted(times):
            state = player.advance(start + at + 0.01)
            new = {p["id"] for p in state["people"]} - seen
            if new:
                _wait(socket, name, new)
                seen.update(new)
    _wait(socket, name, set())
    return sorted(seen)


def _compiled(folder):
    pages = testing.mirror_pages()
    if not pages or not (pages / "room-sources.json").is_file():
        raise ValueError("Build the current viewer with npm ci && npm run build in sdk/apps/mirror or update the SDK.")
    if (folder / "room.json").is_file():
        return False
    sources = json.loads((pages / "room-sources.json").read_text(encoding="utf-8"))
    prefix = f"{folder.name}/room/"
    actual = {prefix + path.name: hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()
              for path in (folder / "room").glob("*.ts")}
    return bool(actual) and actual == {k: v for k, v in sources.items() if k.startswith(prefix)}


def check(folder, cases, *, required):
    binary = _chrome()
    if not binary:
        message = "Room not drawn: Chrome or Chromium was not found. Install Chrome and run pai env check again."
        if required:
            raise ValueError(message)
        return dict(drawn=False, message=message)
    source = f"room/{folder.name}.ts"
    if (folder / "room.json").is_file():
        source = f"room.json and {source}" if (folder / source).is_file() else "room.json"
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, closing(
                testing.lamp_bridge(record=False, trust=secrets.token_hex(24))) as bridge:
            testing.FakeBody(bridge)
            testing.FakeRing(bridge)
            testing.seed_catalog(bridge)
            sim_services.SimServices(bridge)
            bridge.pages = env_cli._viewer(folder, folder.name, target=Path(tmp) / "viewer", trusted=not _compiled(folder))
            with _browser(binary, Path(tmp) / "chrome") as socket:
                people = _draw(socket, bridge, cases, folder.name)
    except (OSError, ValueError, WebSocketException, http.client.HTTPException) as exc:
        raise ValueError(f"{source}: {exc or 'Chrome stopped responding'}") from exc
    return dict(drawn=True, people=people, message=f"Mirror drew {folder.name}. People: {', '.join(people) or 'none'}.")
