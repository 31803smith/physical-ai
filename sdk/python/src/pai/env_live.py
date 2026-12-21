"""Serve the installed environment UI locally. Only the browser connects to the robot."""

import html
import io
import json
import os
import secrets
import subprocess
import sys
import time
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import client


def _address(address):
    url = client._url(address, client.DEFAULT_PORT)
    parts = urlsplit(url)
    if parts.scheme == "ws" and (parts.hostname or "").lower().endswith(".local"):
        # Browser DNS may not see Bonjour names. Keep TLS hostnames for certificate checks.
        from .cli import _hostport, _reach, _TRY_SECONDS

        port = parts.port or 80
        try:
            host = _reach(parts.hostname, port, _TRY_SECONDS).address
        except client._LookupTookAll as slow:
            host = slow.found[0]
        except OSError as exc:
            raise ValueError(f"Could not find {parts.hostname} on this network ({exc}).") from None
        url = parts._replace(netloc=_hostport(host, port)).geturl()
    return url


def _serve(name, address, kind):
    from .testing import mirror_pages

    root = mirror_pages()
    if root is None:
        raise ValueError("Missing environment viewer. Reinstall the SDK.")
    meta = f'<meta name="pai-live" content="{html.escape(address)}" data-name="{html.escape(name)}">'
    page = (root / "index.html").read_text(encoding="utf-8").replace("</head>", meta + "</head>", 1).encode()
    route = "/" + secrets.token_hex(16) + f"?environment=live&kind={kind}"

    class Files(SimpleHTTPRequestHandler):
        def __init__(self, *args):
            super().__init__(*args, directory=str(root))

        def list_directory(self, path):
            self.send_error(404)

        def send_head(self):
            if self.headers.get("Host") != host:
                self.send_error(403)
                return None
            if self.path == "/reachy-mini.bin":
                from .env_model import response

                status, headers, body = response(self.headers, self.server.server_port, kind)
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return io.BytesIO(body)
            if self.path != route:
                return super().send_head()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            return io.BytesIO(page)

        def end_headers(self):
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Files) as server:
        host = f"127.0.0.1:{server.server_port}"
        print(f"http://{host}{route}", flush=True)
        # As with replay, expire idle asset servers. The live socket belongs to the tab.
        server.timeout = 300
        while True:
            start = time.monotonic()
            server.handle_request()
            if time.monotonic() - start >= server.timeout:
                break


def open_live(args):
    from . import environments, robot_cli

    if not args.target or robot_cli.is_virtual(args.target):
        raise ValueError("Choose a real robot with pai env open live --robot NAME.")
    robot = robot_cli.resolve(args.target)
    address = _address(robot.address)
    environments.preflight(robot.model)
    detached = (dict(creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
                if os.name == "nt" else dict(start_new_session=True))
    child = subprocess.Popen([sys.executable, "-m", "pai.env_live", robot.name, address, robot.model],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             cwd=Path(__file__).resolve().parents[1], **detached)
    with child.stdout:
        url = child.stdout.readline().decode().strip()
    if not url.startswith("http://127.0.0.1:"):
        raise ValueError("Could not start live view. Check that the SDK includes the environment viewer.")
    if args.json:
        print(json.dumps(dict(viewer=url, robot=robot.name, kind=robot.model)))
    else:
        from .cli import _tunnel
        from urllib.parse import urlsplit
        if hint := _tunnel("127.0.0.1", urlsplit(url).port):
            print(hint, file=sys.stderr)
        print(f"Live · {robot.name} · {robot.model}\nViewer: {url}\nOpen within five minutes.")
        if not args.no_open:
            try:
                webbrowser.open(url)
            except (webbrowser.Error, OSError):
                pass
    return 0


if __name__ == "__main__":
    _serve(*sys.argv[1:])
