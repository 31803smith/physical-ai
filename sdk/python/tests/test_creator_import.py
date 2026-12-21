from argparse import Namespace
from pathlib import Path
import shutil

import pytest

from pai import cli, env_cli, env_new, env_render, environments


@pytest.fixture
def copy(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(env_new, "bundled", lambda name: name == "dj-club")
    catalog = tmp_path / "catalog"
    catalog.mkdir()
    monkeypatch.setenv("PAI_ENVIRONMENTS", str(catalog))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    assert cli.main(["env", "new", "local-desk"]) == 0
    room = Path("environments/local-desk")
    moved = catalog / room.name
    room.rename(moved)
    assert environments.created(room.name) is None
    return moved


def register(path, trust=True):
    return env_new.register_copy(Namespace(target=None, folder=path, trust=trust, json=False))


def test_trust_registration(copy):
    with pytest.raises(ValueError, match="--trust"):
        env_cli._open(Namespace(name=copy.name))
    with pytest.raises(ValueError, match="--trust"):
        register(copy, False)
    (copy / "examples/good.py").write_text("raise Exception('must not run during import')")
    assert register(copy) == 0
    assert environments.created(copy.name) == copy.resolve()
    assert register(copy) == 0
    other = copy.parent.parent / copy.name
    shutil.copytree(copy, other)
    with pytest.raises(ValueError, match="another environment"):
        register(other)


def test_reject_link_and_reserved(copy):
    alias = copy.parent / "linked"
    alias.symlink_to(copy, target_is_directory=True)
    with pytest.raises(ValueError, match="real environment"):
        register(alias)
    reserved = copy.rename(copy.parent / "dj-club")
    with pytest.raises(ValueError, match="Bundled"):
        register(reserved)


def test_timeout_names_operation():
    class Silent:
        def send(self, _):
            pass

        def recv(self, **kwargs):
            raise TimeoutError
    with pytest.raises(ValueError, match="Page.navigate.*one room at a time"):
        env_render._call(Silent(), "Page.navigate")
