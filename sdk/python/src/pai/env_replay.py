"""Read-only playback on its own loopback port, independent of the simulator."""
from __future__ import annotations

import json
import math
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import environments


def recording(which):
    from .env_cli import MARKER

    match = re.fullmatch(r"(?:runs/)?(last|[1-9][0-9]*)(?:\.json)?", which)
    if not match:
        raise ValueError("Use a run number or last. For example, run pai env replay 2.")
    marker = Path(MARKER)
    if marker.is_symlink() or not marker.is_file():
        raise ValueError("Run pai env replay in the working folder created by pai env open.")
    name = environments.read(marker)["name"]
    path = Path("runs") / (match[1] + ".json")
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError(f"No recording at {path}. Run pai env test first or choose another run number.")
    run = environments.read(path)
    seconds = run.get("elapsed_s")
    if run.get("environment") != name or not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"{path} has no playable time for {name}.")
    # Never serve the project, raw bus traffic, program output or errors.
    view = {k: run[k] for k in ("run", "title", "status", "variation", "place", "joints") if k in run}
    kind = run.get("robot_kind", "lamp")
    if kind not in environments.SIMULATED:
        raise ValueError("This SDK doesn’t recognize the robot model in the recording.")
    view["robot_kind"] = kind
    view["seconds"] = seconds
    keys = ("cast", "poses", "said", "light", "moves", "actions")
    if name == "dj-club" or "physics" in run:
        keys += ("physics",)
    for key in keys:
        rows = run.get(key, [])
        if not isinstance(rows, list) or any(not isinstance(row, dict) or
                not isinstance(row.get("t"), (float, int)) or not math.isfinite(row["t"]) for row in rows):
            raise ValueError(f"Invalid {key} in {path}.")
        view[key] = sorted(rows, key=lambda row: row["t"])
    if name in ("dj-club", "comedy-club") or "physics" in run:
        view["soundtrack"] = run.get("soundtrack", {})
        view["show"] = [dict(t=e["t"], topic=e["topic"], value=e["value"])
                        for e in run.get("timeline", []) if e.get("topic") in
                        ("music/now", "music/volume", "crowd/energy", "world/contact",
                         "crowd/laughter", "crowd/mood", "comedy/sound") and isinstance(e.get("value"), dict)]
    return name, view


def serve(name, folder, root, kind="lamp"):
    from .env_cli import _viewer

    _viewer(folder, name, target=root)
    token = secrets.token_hex(16)
    (root / (token + ".json")).write_bytes(sys.stdin.buffer.read())

    class Files(SimpleHTTPRequestHandler):
        def __init__(self, *args):
            super().__init__(*args, directory=str(root))

        def list_directory(self, path):
            self.send_error(404)

        def send_head(self):
            if self.headers.get("Host") != self.server.server_name_port:
                self.send_error(403)
                return None
            if self.path.split("?", 1)[0] == "/reachy-mini.bin":
                from .env_model import response
                import io
                status, headers, body = response(self.headers, self.server.server_port, kind)
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return io.BytesIO(body)
            return super().send_head()

        def end_headers(self):
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Files) as server:
        server.server_name_port = f"127.0.0.1:{server.server_port}"
        print(f"http://{server.server_name_port}/?environment={name}&replay={token}&kind={kind}", flush=True)
        server.timeout = 300
        while True:
            start = time.monotonic()
            server.handle_request()
            if time.monotonic() - start >= server.timeout:
                break


def replay(args):
    from .env_cli import _browse

    name, view = recording(args.recording)
    if getattr(args, "target", None):
        from . import robot_cli
        selected = robot_cli.resolve(args.target)
        if selected.model != view["robot_kind"]:
            raise ValueError(f"This recording uses {view['robot_kind']}. Run pai env replay without --robot to watch the recorded model.")
    environments.preflight(view["robot_kind"])
    _, folder = environments.resolve(name)
    detached = (dict(creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
                if os.name == "nt" else dict(start_new_session=True))
    payload = json.dumps(view, allow_nan=False).encode()
    child = subprocess.Popen([sys.executable, "-m", "pai.env_replay", name, str(folder.resolve()), view["robot_kind"]],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             cwd=Path(__file__).resolve().parents[1], **detached)
    with child.stdin, child.stdout:
        child.stdin.write(payload)
        child.stdin.close()
        url = child.stdout.readline().decode().strip()
    if not url.startswith("http://127.0.0.1:"):
        raise ValueError("Could not start replay. Check that the SDK includes the viewer.")
    if args.json:
        print(json.dumps(dict(viewer=url, run=view.get("run"), seconds=view["seconds"])))
    else:
        print(f"Replay · {name} · {view['seconds']:g}s  {url}\nOpen within five minutes.")
        if not args.no_open:
            _browse(url, name)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="pai-replay-") as tmp:
        serve(sys.argv[1], Path(sys.argv[2]), Path(tmp), sys.argv[3])
