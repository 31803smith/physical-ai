"""Check a built viewer against this checkout before cutting the Python SDK."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re


def digest(path):
    data = path.read_bytes()
    # Text, whose line endings a Windows checkout changes: by suffix, and the credit files, which have none.
    if path.suffix in {".ts", ".tsx", ".js", ".jsx", ".css", ".html", ".json", ".svg", ".txt", ".md"} or path.name in {"LICENSE", "NOTICE"}:
        data = data.replace(b"\r\n", b"\n")
    return sha256(data).hexdigest()


def files(root):
    for path in root.rglob("*"):
        if path.is_file() and not path.name.startswith("."):
            yield path


def check(root=Path(__file__).resolve().parent):
    repo = root.parents[2]
    dist = root / "dist"
    manifest = dist / "mirror-build.json"
    rebuild = "Run npm ci && npm run build in sdk/apps/mirror before packaging the SDK."
    try:
        data = json.loads(manifest.read_bytes())
        inputs = [root / name for name in ("vite.config.ts", "index.html", "package.json", "package-lock.json")]
        for directory in (root / "src", root / "public", repo / "sdk/apps/lamp-school/src/lamp"):
            inputs.extend(files(directory))
        env = repo / "environments"
        inputs.extend(p for p in files(env)
                      if re.fullmatch(r"[^/]+/((?:environment|physics)\.json|room/[^/]+\.ts)", p.relative_to(env).as_posix()))
        expected = {
            "inputs": {Path(os.path.relpath(p, root)).as_posix(): digest(p) for p in inputs},
            "outputs": {p.relative_to(dist).as_posix(): digest(p) for p in files(dist) if p != manifest},
        }
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Missing or unreadable Mirror build ({exc}). {rebuild}") from exc
    if data != expected or not {"index.html", "assets/mirror.js", "assets/local.js", "room-sources.json"} <= expected["outputs"].keys():
        raise SystemExit(f"Stale or incomplete Mirror build. {rebuild}")


if __name__ == "__main__":
    check()
