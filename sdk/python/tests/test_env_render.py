"""The CLI must distinguish actual rendering, a skipped browser, and an invalid folder."""
import json
from pathlib import Path

import pytest

from pai import cli, env_check, env_render, testing


@pytest.fixture
def candidate(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["env", "new", "check-lobby", "--author", "Sam"]) == 0
    capsys.readouterr()
    return tmp_path / "environments" / "check-lobby"


@pytest.mark.parametrize("extra", ["extra.json", "starter/.env", "examples/bad.py", "room/other.ts", "room/check-lobby-extra.ts", "room/more.json"])
def test_unexpected_files(candidate, extra):
    (candidate / extra).write_text("{}")
    with pytest.raises(ValueError, match="Unexpected file") as exc:
        env_check._validate(candidate)
    assert Path(extra).name in str(exc.value)


def test_browser_missing(candidate, monkeypatch, capsys):
    monkeypatch.setattr(env_render, "_chrome", lambda: None)
    monkeypatch.setattr(env_check, "_play", lambda path, *args: ([], {}))
    assert cli.main(["env", "check", str(candidate)]) == 0
    assert "Room not drawn" in capsys.readouterr().out
    assert cli.main(["env", "check", str(candidate), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["render"]["drawn"] is False
    assert cli.main(["env", "check", str(candidate), "--require-render"]) != 0
    assert "Room not drawn" in capsys.readouterr().err


def test_missing_guest(monkeypatch):
    state = dict(place="lobby", drawn="lobby", people=["ana"])
    monkeypatch.setattr(env_render, "_call", lambda *a, **k: {"result": {"value": state}})
    monkeypatch.setattr(env_render, "DRAW_TIMEOUT", 0.1)
    with pytest.raises(ValueError, match="waiting for guests in Mirror: sam"):
        env_render._wait(None, "lobby", {"ana", "sam"})


def test_page_exception():
    with pytest.raises(ValueError, match="line 6: missing counter"):
        env_render._event("Runtime.exceptionThrown", {"exceptionDetails": {"lineNumber": 5, "text": "missing counter"}})


def test_browser_detects_broken_source(candidate):
    if not env_render._chrome() or not testing.mirror_pages() or not (testing.mirror_pages() / "room-sources.json").exists():
        pytest.skip("Requires Chrome and a built environment viewer")
    source = candidate / "room/check-lobby.ts"
    source.parent.mkdir(exist_ok=True)
    source.write_text("export function build(ctx) { throw new Error('missing counter') }", encoding="utf-8")
    _, cases = env_check._validate(candidate)
    with pytest.raises(ValueError, match=r"room/check-lobby.ts.*missing counter"):
        env_render.check(candidate, cases, required=True)
