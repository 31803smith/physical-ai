"""The release must not package the previous viewer, even after a fresh checkout."""
import json
from pathlib import Path
import runpy

import pytest


def test_release_requires_current_viewer(tmp_path):
    mirror = Path(__file__).resolve().parents[2] / "apps/mirror"
    guard = runpy.run_path(str(mirror / "check_build.py"))
    check, digest = guard["check"], guard["digest"]
    root = tmp_path / "sdk/apps/mirror"
    dist = root / "dist"
    inputs = ["index.html", "vite.config.ts", "package.json", "package-lock.json",
              "../../../environments/lobby/physics.json", "src/viewer/local.tsx", "../../../environments/lobby/room/lobby.ts"]
    outputs = ["index.html", "assets/mirror.js", "assets/local.js", "room-sources.json"]
    for base, names in [(root, inputs), (dist, outputs)]:
        for name in names:
            path = base / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"original\n")
    with pytest.raises(SystemExit, match="npm run build"):
        check(root)
    manifest = {"inputs": {n: digest(root / n) for n in inputs},
                "outputs": {n: digest(dist / n) for n in outputs}}
    (dist / "mirror-build.json").write_text(json.dumps(manifest))
    (root / inputs[-1]).write_bytes(b"original\r\n")
    check(root)
    for path in (root / inputs[-1], root / inputs[-2], root / inputs[-3], dist / "assets/local.js"):
        path.write_bytes(b"changed")
        with pytest.raises(SystemExit, match="Stale"):
            check(root)
        path.write_bytes(b"original\n")
    (tmp_path / "environments/lobby/environment.json").write_text("{}")
    with pytest.raises(SystemExit, match="Stale"):
        check(root)


@pytest.mark.parametrize("command", ["bdist_wheel", "sdist"])
def test_checkout_ignores_leftover_sdist_viewer(tmp_path, command):
    import shutil
    import subprocess
    import sys

    source = Path(__file__).resolve().parents[1]
    sdk = tmp_path / "sdk/python"
    mirror = tmp_path / "sdk/apps/mirror"
    mirror.mkdir(parents=True)
    (sdk / "mirror-dist").mkdir(parents=True)
    (sdk / "mirror-dist/index.html").write_text("stale")
    (sdk / "setup.cfg").write_text("[metadata]\nname = fixture\nversion = 1.0\n[options]\npackages = sample\n")
    (sdk / "sample").mkdir()
    (sdk / "sample/__init__.py").touch()
    shutil.copy(source / "setup.py", sdk)
    shutil.copy(source.parent / "apps/mirror/check_build.py", mirror)
    result = subprocess.run([sys.executable, "setup.py", command], cwd=sdk,
                            capture_output=True, text=True)
    assert result.returncode != 0
    assert "npm run build" in result.stderr
