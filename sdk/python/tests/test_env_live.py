"""A live view uses a named device and never starts a simulation."""
from contextlib import closing
import json
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from pai import cli, env_live, robot_cli, robots, testing


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("PAI_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("ROBOT", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(env_live.webbrowser, "open", lambda url: pytest.fail("opened browser"))


@pytest.mark.parametrize("args", [[], ["--robot", "lamp"]])
def test_requires_real_robot(monkeypatch, capsys, args):
    if args:
        with robots.registry() as db:
            db["current"] = robots.add(db, "lamp", "kitchen", "127.0.0.1:18765")
    monkeypatch.setattr(robot_cli, "_resolve", lambda *a: pytest.fail("resolved virtual robot"))
    assert cli.main(["env", "open", "live", *args, "--json"]) == 2
    error = json.loads(capsys.readouterr().out)["error"]
    assert "real robot" in error and "pai robot use NAME" in error and "--robot NAME" in error


def test_mdns_uses_reached_ip(monkeypatch):
    monkeypatch.setattr(cli, "_reach", lambda *a: SimpleNamespace(address="192.0.2.7"))
    assert env_live._address("kitchen.local:8765") == "ws://192.0.2.7:8765"
    assert env_live._address("wss://kitchen.local/") == "wss://kitchen.local/"


@pytest.mark.parametrize("explicit", [False, True])
def test_live_page(monkeypatch, capsys, tmp_path, explicit):
    if not testing.mirror_pages():
        pytest.skip("viewer not built")
    with robots.registry() as db:
        robots.add(db, "lamp", "kitchen", "127.0.0.1:18765")
    with closing(testing.lamp_bridge(metadata={"robot_kind": "lamp"})) as bridge:
        with robots.registry() as db:
            robots.add(db, "lamp", "lamp-1a2b", f"127.0.0.1:{bridge.port}")
        assert cli.main(["robot", "use", "lamp-1a2b", "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["current"]
        port = 18765 if explicit else bridge.port
    children = []
    popen = env_live.subprocess.Popen

    def spawn(*args, **kwargs):
        children.append(popen(*args, **kwargs))
        return children[-1]

    monkeypatch.setattr(env_live.subprocess, "Popen", spawn)
    try:
        if explicit:
            assert cli.main(["env", "open", "live", "--robot", "kitchen", "--json"]) == 0
            result = json.loads(capsys.readouterr().out)
            assert result["robot"] == "kitchen" and result["kind"] == "lamp"
            url = result["viewer"]
        else:
            opened = []
            monkeypatch.setattr(env_live.webbrowser, "open", opened.append)
            assert cli.main(["env", "open", "live"]) == 0
            assert "Live · lamp-1a2b · lamp" in capsys.readouterr().out
            url, = opened
        assert robots.read()["current"] == "lamp-1a2b"
        assert url.startswith("http://127.0.0.1:")
        with urlopen(url, timeout=5) as response:
            page = response.read().decode()
            assert f'name="pai-live" content="ws://127.0.0.1:{port}"' in page
            assert response.headers["X-Frame-Options"] == "DENY"
        with pytest.raises(HTTPError) as error:
            urlopen(Request(url, headers={"Host": "elsewhere.invalid"}), timeout=5)
        assert error.value.code == 403
        assert not (tmp_path / "live").exists()
    finally:
        for child in children:
            child.terminate()
            child.wait(timeout=5)
