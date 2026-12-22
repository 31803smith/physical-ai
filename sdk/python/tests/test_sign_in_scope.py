"""Developer sign-in data stays out of programs, skills and submissions."""
import os
import time
from contextlib import closing

import pytest

from pai import client, connect, env_submit, skills, testing
from pai.store import client as auth


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "demo"
    root.mkdir()
    for name in ("main.py", "skill.toml", "SKILL.md"):
        (root / name).write_text("")
    monkeypatch.setenv("PAI_HOME", str(root / "config"))
    return root


@pytest.mark.parametrize("pack", [client.app_files, skills.skill_files, env_submit.pack])
def test_project_cannot_send_sign_in_file(project, pack):
    (project / "store.json").write_text("{}")  # unrelated project file
    pack(project)
    auth.save_token("dummy", auth.PRODUCTION)
    with pytest.raises(ValueError, match="sign-in file"):
        pack(project)


def test_alias_of_sign_in_file(project):
    saved = auth.save_token("dummy", auth.PRODUCTION)
    alias = project / "other.py"
    os.link(saved, alias)
    with pytest.raises(ValueError, match="sign-in file"):
        client.app_files(alias)


def test_publish_folder_rejects_sign_in_file(project, monkeypatch):
    from pai.store import check
    from test_store import make_app

    folder = make_app(project)
    monkeypatch.setenv("PAI_HOME", str(folder / "src" / "gym_coach"))
    auth.save_token("dummy", auth.PRODUCTION)
    assert any("sign-in file" in error for error in check(folder).errors)


def test_deployed_program_does_not_inherit_store_tokens_or_voice_key(project, monkeypatch):
    for key in ("PAI_STORE_TOKEN", "LAMP_STORE_TOKEN", "ELEVENLABS_API_KEY"):
        monkeypatch.setenv(key, "dummy")
    program = project / "main.py"
    program.write_text("import os\nprint('present', 'PAI_STORE_TOKEN' in os.environ, 'LAMP_STORE_TOKEN' in os.environ, 'ELEVENLABS_API_KEY' in os.environ)\n")
    with closing(testing.lamp_bridge(fast=True)) as bridge:
        testing.SimApps(bridge)
        with connect(f"127.0.0.1:{bridge.port}") as robot:
            name = robot.deploy(program)["name"]
            until = time.monotonic() + 5
            while time.monotonic() < until:
                for row in robot.call("apps/logs", {"name": name})["lines"]:
                    if row["line"].startswith("present "):
                        assert row["line"] == "present False False False"
                        return
                time.sleep(0.05)
            pytest.fail("program did not report its environment")
