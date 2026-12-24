"""A program for an environment you made: accepted once the environment is on the site, explained before that."""
import json

import pytest
from pai import cli, env_publish, env_submit, environments


@pytest.fixture
def working(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("PAI_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PAI_SITE_URL", "http://127.0.0.1:8800")
    source = tmp_path / "environments" / "my-place"
    source.mkdir(parents=True)
    monkeypatch.setenv("PAI_ENVIRONMENTS", str(source.parent))
    (source / "environment.json").write_text(json.dumps({"name": "my-place", "scored_by": "goals"}))
    environments.remember(source)
    folder = tmp_path / "my-place"
    folder.mkdir()
    (folder / ".pai-env.json").write_text(json.dumps({"name": "my-place"}))
    (folder / "main.py").write_text("pass")
    monkeypatch.chdir(folder)
    return source


@pytest.mark.parametrize("flags", [[], ["--dry-run"]])
def test_the_environment_goes_first(working, monkeypatch, capsys, flags):
    monkeypatch.setattr(env_publish, "published", lambda name: None)
    for function in ("credential", "pack", "request"):
        monkeypatch.setattr(env_submit, function, lambda *args: pytest.fail("must refuse first"))
    assert cli.main(["env", "submit", *flags]) != 0
    out, err = capsys.readouterr()
    assert not out and err.splitlines() == [
        f"pai: my-place is not on http://127.0.0.1:8800 yet. Submit the environment first: pai env submit {working.resolve()}"]


def test_then_its_programs_are_played(working, monkeypatch, capsys):
    monkeypatch.setattr(env_publish, "published", lambda name: {"id": name})
    monkeypatch.setattr(env_submit, "credential", lambda: "t" * 43)
    asked = []

    def request(method, path, token, body=None):
        asked.append((method, path))
        return dict(status="done", run_id="abc", score=None, reasons=[], rank=None, message="Your run has been played. Watch it here.")

    monkeypatch.setattr(env_submit, "request", request)
    assert cli.main(["env", "submit"]) == 0
    assert asked == [("POST", "/api/submit?environment=my-place")]
    assert capsys.readouterr().out == "Your run has been played. Watch it here.\nhttp://127.0.0.1:8800/my-place/abc\n"
