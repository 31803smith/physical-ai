"""Exercise Mirror in a fresh headless Chrome profile. No browser extension or Node install needed."""
from __future__ import annotations

from contextlib import closing, contextmanager, suppress
import base64
import hashlib
import io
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
_WINDOWS = os.name == "nt"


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


class _RenderBridge(testing.FakeBridge):
    """A single headless viewer with a manual clock and a bounded CDP wait."""

    def __init__(self):
        super().__init__(record=False, fast=True, trust=secrets.token_hex(24))
        self.add_topic("room/presence", "pai_msgs/RoomPresence", kept=testing.PRESENCE, kind="latest")
        self.add_topic("body/joint_states", "pai_msgs/JointState", kind="latest")
        self.add_topic("air/state", "pai_msgs/AirState", kept={"co2_ppm": 612}, kind="latest")
        self.add_topic("voice/heard", "pai_msgs/Speech", kind="event")

    def _http(self, connection, request):
        # Cold software shaders can block Chrome longer than the default ping.
        connection.ping_interval = None
        return super()._http(connection, request)

    def _watching(self):
        # The normal live watchdog would drop this paused client mid-compile.
        # _wait owns the deadline and _browser always tears down the session.
        pass


def _page(profile, proc):
    deadline = time.monotonic() + DRAW_TIMEOUT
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
    if proc.poll() is None:
        raise ValueError("Chrome timed out during startup. Retry with one room at a time.")
    raise ValueError("Chrome did not start. Check that headless Chrome can run on this machine.")


@contextmanager
def _browser(binary, profile):
    args = [binary, "--headless", "--disable-extensions", "--disable-component-update", "--disable-default-apps",
            "--use-mock-keychain", "--password-store=basic", "--enable-automation", "--no-first-run",
            "--no-default-browser-check", "--disable-background-networking",
            "--enable-unsafe-swiftshader", "--window-size=1280,800", "--remote-debugging-port=0",
            f"--user-data-dir={profile}", "about:blank"]
    if _WINDOWS and os.getenv("CI"):
        args.insert(1, "--use-angle=swiftshader-webgl")
    proc = subprocess.Popen(args, cwd=profile.parent, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        # _call bounds each command. Background pings otherwise time out while
        # a slow software renderer or a manual scene jump is filling CDP's queue.
        with connect(_page(profile, proc), proxy=None, open_timeout=15, close_timeout=1,
                     ping_interval=None) as socket:
            try:
                yield socket
            finally:
                # Let Chrome close its own renderer, GPU and utility processes.
                with suppress(OSError, WebSocketException):
                    socket.send(json.dumps({"id": 2, "method": "Browser.close"}))
    finally:
        _stop_browser(proc)


def _stop_browser(proc):
    try:
        proc.wait(timeout=5)
        return
    except subprocess.TimeoutExpired:
        pass
    if os.name == "nt" and proc.poll() is None:
        # Only the process tree we launched with this disposable profile.
        tool = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
        with suppress(OSError, subprocess.TimeoutExpired):
            subprocess.run([str(tool), "/PID", str(proc.pid), "/T", "/F"], timeout=8,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=5)


_ERRORS = """
window.addEventListener('error', e => { window.paiDrawError ||= e.message + ' at line ' + e.lineno; });
window.addEventListener('unhandledrejection', e => { window.paiDrawError ||= String(e.reason); });
"""
# Chrome can lose a loopback connection while software WebGL compiles the
# room. Retry transport failures for bundled people only. HTTP errors,
# decoder failures and missing guests must still fail the render check.
_PEOPLE = """
{
  // Slow software renderers need time for asset reads and socket traffic.
  const frame = window.requestAnimationFrame.bind(window);
  const cancel = window.cancelAnimationFrame.bind(window);
  const pending = new Map();
  window.requestAnimationFrame = callback => {
    const key = setTimeout(() => pending.set(key, frame(time => {
      pending.delete(key);
      callback(time);
    })), 200);
    return key;
  };
  window.cancelAnimationFrame = key => {
    clearTimeout(key);
    if (pending.has(key)) cancel(pending.get(key));
    pending.delete(key);
  };
  const get = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = new URL(input instanceof Request ? input.url : input, location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith('/mirror/people/') ||
        !url.pathname.endsWith('.glb') || (init?.method || input.method || 'GET') !== 'GET')
      return get(input, init);
    for (let attempt = 0; ; attempt++) {
      try {
        const response = await get(input, init);
        if (!response.ok) return response;
        return new Response(await response.arrayBuffer(), {headers: response.headers});
      } catch (error) {
        if (!(error instanceof TypeError) || attempt === 2)
          throw new Error(url.pathname + ': ' + error);
        await new Promise(resolve => setTimeout(resolve, 300 * (attempt + 1)));
      }
    }
  };
}
"""
_STATE = """(() => {
  const canvas = document.querySelector('.pg-room-canvas');
  const error = document.querySelector('.viewer-error, .pg-room-state.is-failed');
  return {error: window.paiDrawError || error?.textContent, place: canvas?.dataset.place, drawn: canvas?.dataset.drawn,
          geometry: canvas?.dataset.roomGeometry, loose: JSON.parse(canvas?.dataset.drawnLoose || "[]"),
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
    deadline = time.monotonic() + DRAW_TIMEOUT
    while True:
        remaining = deadline - time.monotonic()
        try:
            if remaining <= 0:
                raise TimeoutError
            item = json.loads(socket.recv(timeout=remaining))
        except TimeoutError as error:
            raise ValueError(f"Chrome timed out during {method} after {DRAW_TIMEOUT} s. "
                             "Retry with one room at a time.") from error
        if item.get("id") == 1:
            if "error" in item:
                raise ValueError(item["error"]["message"])
            return item["result"]
        _event(item.get("method"), item.get("params", {}))


def _wait(socket, name, expected, loose=(), *, refresh=None):
    budget = 2 * DRAW_TIMEOUT if _WINDOWS else DRAW_TIMEOUT
    deadline = time.monotonic() + 2 * budget
    retry_at = time.monotonic() + 2
    # Shader compilation and character loading can each take a full timeout
    # on software WebGL. Start the second budget only once the room draws.
    room_ready = False
    confirmed_once = False
    loose_since = None
    empty_since = None
    ready = False
    while time.monotonic() < deadline:
        reply = _call(socket, "Runtime.evaluate", expression=_STATE, returnByValue=True)
        state = reply["result"].get("value") or {}
        if state.get("error"):
            raise ValueError(state["error"][:400])
        drawn = state.get("place") == name == state.get("drawn") and not state.get("loading")
        # A cold shader compile can take several seconds after Mirror selects
        # the place. Only count empty frames once the loading screen is gone.
        if not state.get("loading") and not state.get("drawn") and state.get("place") == name:
            empty_since = empty_since or time.monotonic()
            if time.monotonic() - empty_since > 2:
                raise ValueError("build(ctx) returned no visible room mesh. Check root, geometry and materials.")
        else:
            empty_since = None
        missing = expected.difference(state.get("people", []))
        unseen = set(loose).difference(state.get("loose", []))
        if drawn and not room_ready:
            room_ready = True
            deadline = time.monotonic() + budget
        if missing and refresh is not None and time.monotonic() >= retry_at:
            # The manual scene is frozen between arrivals. Repeat its retained
            # stage for late listeners without advancing the clock or script.
            refresh()
            retry_at = time.monotonic() + 2
        if drawn and unseen:
            loose_since = loose_since or time.monotonic()
            if time.monotonic() - loose_since > 2:
                raise ValueError("physics.json loose objects not drawn: " + ", ".join(sorted(unseen)) +
                                 ". Give each a visible mesh on a named child of root in the camera view.")
        if drawn and not missing and not unseen:
            if ready:
                return state.get("geometry")
            ready = True
            # Allow one confirmation even if the first complete poll was late.
            if not confirmed_once:
                confirmed_once = True
                deadline = max(deadline, time.monotonic() + 1)
        else:
            ready = False
        time.sleep(0.2)
    if not drawn:
        raise ValueError("Mirror did not draw the room. Check build(ctx), visible geometry and WebGL.")
    if missing:
        raise ValueError("Chrome timed out waiting for guests in Mirror: " + ", ".join(sorted(missing))
                         + ". Check scene.json and challenge.json, then retry one room at a time.")
    if unseen:
        raise ValueError("physics.json loose objects not drawn: " + ", ".join(sorted(unseen)))
    raise ValueError("Chrome timed out confirming the rendered room. Retry one room at a time.")


def _opening(socket):
    # Let Chrome composite the WebGL canvas. Hide controls without changing layout.
    _call(socket, "Runtime.evaluate", expression="""new Promise(resolve => {
      const style = document.createElement('style');
      style.textContent = '* {visibility:hidden!important} canvas.pg-room-canvas {visibility:visible!important}';
      document.head.appendChild(style);
      requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)));
    })""", awaitPromise=True)
    return base64.b64decode(_call(socket, "Page.captureScreenshot", format="jpeg", quality=92)["data"], validate=True)


def _save_picture(folder, data):
    from PIL import Image
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as image:
        if image.size != (1280, 720):
            raise ValueError("Expected a 1280 × 720 room capture.")
        image.load()
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        staged = Path(tmp) / "picture.jpg"
        staged.write_bytes(data)
        staged.replace(folder / "picture.jpg")


def _drain(socket):
    # No command is outstanding between manual jumps. Drain queued network
    # events and page errors without waiting for a new frame or a round trip.
    for _ in range(128):
        try:
            item = json.loads(socket.recv(timeout=0))
        except TimeoutError:
            break
        _event(item.get("method"), item.get("params", {}))


def _advance(player, at):
    # The opening frame already verified the physical model and loose meshes.
    # Guest arrivals need scene events only. Keep the initial poses instead of
    # integrating minutes of idle physics alongside a software WebGL renderer.
    physics = player.physics
    if physics is None:
        return player.advance(at)
    player.physics = None
    try:
        state = player.advance(at)
    finally:
        player.physics = physics
    physics.publish()
    return state


def _draw(socket, bridge, cases, name, loose=(), exporting=False, *, capture=None, opening=False):
    if not any(channel["topic"] == "sim/facts" for channel in bridge.channels.values()):
        bridge.add_topic("sim/facts", kind="latest")
    player = sim_scenes.Player(bridge, lambda *_: None)
    kind = cases[0][0].get("robot_kind", "lamp")
    if kind == "reachy-mini":
        from . import reachy_body
        player = reachy_body.install(bridge, player)
        bridge.viewer_kind = lambda: kind
    player.scene(cases[0][0])
    for domain in ("Runtime", "Network", "Page"):
        _call(socket, domain + ".enable")
    _call(socket, "Page.addScriptToEvaluateOnNewDocument", source=_ERRORS + (_PEOPLE if _WINDOWS else ""))
    url = f"http://127.0.0.1:{bridge.port}/?environment={name}&checkRoom=1&kind={kind}"
    # Leave quality automatic. Forcing low disables the software-renderer
    # path that skips HDR convolution and eager shader compilation.
    # Keep the same camera and CSS layout. Software WebGL needs fewer
    # pixels for validation, but saved opening pictures use full resolution.
    _call(socket, "Emulation.setDeviceMetricsOverride", width=1280, height=720,
          deviceScaleFactor=1 if capture is not None else 0.5, mobile=False)
    _call(socket, "Page.navigate", url=url + ("&exportPhysics=1" if exporting else ""))
    seen = {p["id"] for p in player.stage()["people"]}
    initial = _wait(socket, name, seen, loose, refresh=player.stage)
    if opening:
        return sorted(seen), _geometry(initial)
    if capture is not None:
        capture.append(_opening(socket))
    # Visit the first appearance of each guest, including people who start away.
    # The simulator clock is manual so a slow GPU cannot miss an arrival.
    for scene, moment, facts, _ in cases:
        player.scene(scene)
        bridge.emit("sim/facts", facts, keep=True)
        player.play({"moment": moment["name"]})
        times = {0, *(step["at"] for step in moment.get("steps", []) if step.get("do") == "walk" and step["to"] != "away")}
        start = player.last
        for at in sorted(times):
            state = _advance(player, start + at + 0.01)
            _drain(socket)
            new = {p["id"] for p in state["people"]} - seen
            if new:
                _wait(socket, name, new, refresh=player.stage)
                seen.update(new)
    geometry = _wait(socket, name, set())
    return sorted(seen), _geometry(geometry)


def _geometry(raw):
    """Only kit builds supply collision metadata. Absence says nothing about collisions."""
    if raw is None:
        return None
    try:
        data = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid roomGeometry JSON from Mirror") from exc
    if (not isinstance(data, dict) or "frame" not in data
            or not all(isinstance(data.get(key), list) for key in ("solids", "missing", "changes"))
            or not all(isinstance(item, str) for key in ("missing", "changes") for item in data[key])
            or not all(isinstance(item, dict) and {"part", "shape", "position", "size", "turn"} <= item.keys()
                       for item in data["solids"])):
        raise ValueError("Invalid roomGeometry from Mirror. Check frame, solids, missing and changes.")
    return data


def _compiled(folder):
    pages = testing.mirror_pages()
    if not pages or not (pages / "room-sources.json").is_file():
        raise ValueError("Build the current viewer with npm ci && npm run build in sdk/apps/mirror or update the SDK.")
    sources = json.loads((pages / "room-sources.json").read_text(encoding="utf-8"))
    prefix = f"{folder.name}/room/"
    actual = {prefix + path.name: hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()
              for path in (folder / "room").glob("*.ts")}
    return bool(actual) and actual == {k: v for k, v in sources.items() if k.startswith(prefix)}


def _loose(folder):
    if json.loads((folder / "environment.json").read_text(encoding="utf-8")).get("physics") != "mujoco":
        return []
    world = json.loads((folder / "physics.json").read_text(encoding="utf-8"))
    loose = world.get("loose", [])
    if not isinstance(loose, list) or any(not isinstance(obj, dict) or not isinstance(obj.get("id"), str)
                                         or not obj["id"].strip() for obj in loose):
        raise ValueError("physics.json: loose must be an array of objects with a nonempty id.")
    names = [obj["id"] for obj in loose]
    if len(names) != len(set(names)):
        raise ValueError("physics.json: each loose object needs a unique id.")
    return names


def _stamp(folder, kind="lamp"):
    """Cache a successful draw only for the selected source, SDK and current user state."""
    from . import env_preview, sim_background
    pages = testing.mirror_pages()
    files = list(env_preview._files(folder))
    files.extend(path for path, _ in env_cli._assets(folder, "room"))
    files.extend((pages / "index.html", pages / "room-sources.json", Path(__file__)))
    digest = hashlib.sha256(kind.encode())
    for path in sorted(files):
        digest.update(os.fsencode(path))
        if path.is_file():
            stat = path.stat()
            digest.update(str((stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)).encode())
    cache = sim_background.folder().resolve() / "drawn-rooms" / (folder.name + ".json")
    return cache, digest.hexdigest()


def ensure_opening(folder, scene, moment, facts):
    """Reject a broken registered room before switching away from the current viewer."""
    kind = scene.get("robot_kind", "lamp")
    cache, token = _stamp(folder, kind)
    if cache.is_file() and not cache.is_symlink() and cache.read_bytes() == token.encode():
        return
    try:
        check(folder, [(scene, moment, facts, {})], required=True, opening=True)
    except ValueError as exc:
        raise ValueError(f"Cannot open {folder.name}. {exc} Fix the source and run "
                         f'pai env check "{folder}" --require-render, then retry open.') from exc
    if _stamp(folder, kind)[1] != token:
        raise ValueError(f"{folder.name} changed during preview. Retry pai env open {folder.name}.")


def check(folder, cases, *, required, exporting=False, picture=False, opening=False):
    binary = _chrome()
    if not binary:
        message = "Room not drawn: Chrome or Chromium was not found. Install Chrome and run pai env check again."
        if required:
            raise ValueError(message)
        return dict(drawn=False, message=message)
    from . import environments, env_preview
    stamp = None
    if not exporting and environments.created(folder.name) == folder.resolve():
        stamp = _stamp(folder.resolve(), cases[0][0].get("robot_kind", "lamp"))
    loose = [] if exporting else _loose(folder)
    source = f"room/{folder.name}.ts"
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, closing(
                _RenderBridge() if _WINDOWS else testing.lamp_bridge(record=False, trust=secrets.token_hex(24))) as bridge:
            testing.FakeBody(bridge)
            testing.FakeRing(bridge)
            testing.seed_catalog(bridge)
            sim_services.SimServices(bridge)
            bridge.pages = env_cli._viewer(folder, folder.name, target=Path(tmp) / "viewer", trusted=not _compiled(folder))
            with _browser(binary, Path(tmp) / "chrome") as socket:
                if opening:
                    people, geometry = _draw(socket, bridge, cases, folder.name, loose, opening=True)
                elif picture:
                    capture = []
                    people, geometry = _draw(socket, bridge, cases, folder.name, loose, exporting, capture=capture)
                    _save_picture(folder, capture[0])
                else:
                    people, geometry = _draw(socket, bridge, cases, folder.name, loose, exporting)
    except (OSError, ValueError, WebSocketException, http.client.HTTPException) as exc:
        raise ValueError(f"{source}: {exc or 'Chrome stopped responding'}") from exc
    if stamp is not None and stamp == _stamp(folder.resolve(), cases[0][0].get("robot_kind", "lamp")):
        cache, token = stamp
        cache.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        env_preview._write(cache, token.encode())
    result = dict(drawn=True, people=people, message=f"Mirror drew {folder.name}. People: {', '.join(people) or 'none'}.")
    if loose:
        result["loose"] = loose
        result["message"] += " Loose objects: " + ", ".join(loose) + "."
    if geometry is not None:
        result["geometry"] = geometry
    return result
