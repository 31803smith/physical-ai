"""Operation names use the existing transport and keep existing calls silent."""
import warnings

import pytest

import pai
from pai import skills


def test_names_use_the_same_bridge(bridge, conn):
    bridge.add_service("apps/list", lambda _: [{"name": "hello"}])
    bridge.add_service("skills/list", lambda _: {"ok": True, "skills": []})
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        assert pai.think_fast("Hi") == conn.think_fast("Hi")
        assert pai.program.ls() == conn.program.ls() == [{"name": "hello"}]
        assert pai.skill.ls() == []
        assert pai.apps() == conn.apps() == pai.program.ls()
        assert skills.list_skills() == pai.skill.ls()


def test_registry_and_working_folder_are_isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("PAI_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    assert pai.robot.info() in pai.robot.ls()
    (tmp_path / "pai.py").write_text("raise RuntimeError('shadowed')")
    with pytest.raises(pai.LampError, match="working folder"):
        pai.env.test(tmp_path)


@pytest.mark.parametrize("old, new, args", [
    ("deploy", "deploy", ("hello.py",)),
    ("apps", "ls", ()),
    ("logs", "logs", ("hello",)),
    ("start_app", "start", ("hello",)),
    ("stop_app", "stop", ("hello",)),
    ("remove_app", "rm", ("hello",)),
])
@pytest.mark.filterwarnings("error::DeprecationWarning")
def test_program_names_share_the_same_connection(monkeypatch, conn, old, new, args):
    monkeypatch.setattr(conn, old, lambda *a, **kw: "ok")
    assert getattr(pai, old)(*args) == getattr(pai.program, new)(*args) == "ok"


def test_skill_names_are_aliases():
    assert skills.push_skill is pai.skill.deploy
    assert skills.list_skills is pai.skill.ls
    assert skills.check_skill is pai.skill.check
    assert skills.remove_skill is pai.skill.rm
