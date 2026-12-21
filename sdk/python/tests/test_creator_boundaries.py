"""Creator filesystem, listener and submission contracts. No external service."""
from contextlib import closing
from http.client import HTTPConnection
import io
import zipfile

import pytest

from pai import sim_worker, cli, env_cli, env_remix, env_submit, testing


def test_source_requires_a_file_inside_the_environment(tmp_path):
    root = tmp_path.resolve() / "studio"
    root.mkdir()
    other = root.parent / "picture.jpg"
    other.write_bytes(b"private")
    with pytest.raises(ValueError):
        env_cli._source(root, other)


def test_remix_rejects_linked_input(tmp_path, monkeypatch):
    source = tmp_path / "studio"
    target = tmp_path / "copy"
    source.mkdir()
    target.mkdir()
    (target / "environment.json").write_text('{"robot":"lamp"}')
    outside = tmp_path / "outside.json"
    outside.write_text("{}")
    (source / "scene.json").symlink_to(outside)
    monkeypatch.setattr(env_remix.data, "resolve", lambda name: ({}, source))
    monkeypatch.setattr(env_remix.data, "created", lambda name: source.resolve())
    with pytest.raises(ValueError, match="unsafe public file scene.json"):
        env_remix.copy_public("studio", target)
    assert not (target / "scene.json").exists()


def test_viewer_listener_and_public_files(tmp_path, monkeypatch):
    pages = tmp_path / "viewer"
    pages.mkdir()
    (pages / "index.html").write_bytes(b"studio")
    outside = tmp_path / "notes.txt"
    outside.write_bytes(b"private")
    (pages / "linked.txt").symlink_to(outside)
    start = testing.lamp_bridge

    class Checked(Exception):
        pass

    def inspect(**options):
        with closing(start(**options)) as bridge:
            assert bridge._server.socket.getsockname() == ("127.0.0.1", bridge.port)
            bridge.pages = pages
            for path, expected in [("/", 200), ("/notes.txt", 404), ("/linked.txt", 404)]:
                with closing(HTTPConnection("127.0.0.1", bridge.port, timeout=5)) as client:
                    client.request("GET", path)
                    response = client.getresponse()
                    body = response.read()
                    assert response.status == expected
                    assert b"private" not in body
                    if expected == 200:
                        assert body == b"studio"
        raise Checked

    monkeypatch.setattr(testing, "lamp_bridge", inspect)
    monkeypatch.setattr(cli, "_sim_trust", lambda: None)
    with pytest.raises(Checked):
        sim_worker.main(["--mirror", str(pages), "--port", "0", "--fast"])


def test_submission_contains_only_expected_program_files(tmp_path):
    root = tmp_path / "program"
    keep = {"main.py": b"pass", "lib/helper.py": b"pass", "facts.json": b"{}"}
    for name in [*keep, ".env", ".pai-env.json", ".git/config", "runs/log.json",
                 "lib/.hidden", "lib/__pycache__/cache.pyc", "node_modules/m.js",
                 "venv/bin/python", "AGENTS.md", "PROBLEM.md", "CLAUDE.md", "TOPICS.md"]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(keep.get(name, b"private"))
    with zipfile.ZipFile(io.BytesIO(env_submit.pack(root))) as archive:
        assert sorted(archive.namelist()) == sorted(keep)
        assert {name: archive.read(name) for name in keep} == keep
    outside = tmp_path / "other"
    outside.write_bytes(b"private")
    (root / "lib/link.py").symlink_to(outside)
    with pytest.raises(ValueError, match="symbolic"):
        env_submit.pack(root)
