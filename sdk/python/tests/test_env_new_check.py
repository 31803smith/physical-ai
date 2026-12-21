import json
import sys
from pathlib import Path

import pytest

from pai import cli, env_check, env_render


@pytest.fixture
def folder(tmp_path, monkeypatch):
    # A source checkout can predate the viewer build. Browser integration is
    # tested in test_env_render and required by the environment workflow.
    monkeypatch.setattr(env_render, "_chrome", lambda: None)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PAI_ENV_JUDGE", raising=False)
    assert cli.main(["env", "new", "welcome-desk", "--author", "Sam"]) == 0
    return tmp_path / "environments" / "welcome-desk"


def test_new_check_and_variants(folder, monkeypatch, capsys):
    challenge = folder / "challenge.json"
    job = json.loads(challenge.read_text())
    job["practice"][0]["variants"] = [{"facts": {"one": 1}, "title": "Second ring"}]
    challenge.write_text(json.dumps(job))
    monkeypatch.chdir(folder)
    capsys.readouterr()
    assert cli.main(["env", "check", "--speed", "3", "--json", "--require-score"]) == 0
    report = json.loads(capsys.readouterr().out)
    from pai import testing
    pages = testing.mirror_pages()
    packaged = pages and (pages / "creator-desk.jpg").is_file()
    assert report["picture"] == ([1280, 720] if packaged else [960, 540])
    assert report["results"] == [dict(variation=i, good=1, weak=0, source="goals") for i in range(2)]


def test_no_overwrite_or_escape(folder):
    program = folder / "starter/main.py"
    program.write_text("edited")
    assert cli.main(["env", "new", folder.name]) != 0
    assert program.read_text() == "edited"
    assert cli.main(["env", "new", "../unsafe"]) != 0


@pytest.mark.parametrize("file", ["picture.jpg", "examples/good.py", "room/welcome-desk.ts", "scene.json",
                                  "challenge.json", "environment.json", "starter/main.py"])
def test_bad_file(folder, file):
    (folder / file).write_bytes(b"!")
    assert cli.main(["env", "check", str(folder)]) != 0


def test_crash(folder, capsys):
    (folder / "examples/good.py").write_text("raise SystemExit(7)")
    assert cli.main(["env", "check", str(folder)]) != 0
    assert "good.py exited 7" in capsys.readouterr().err


def test_tie(folder, capsys):
    (folder / "examples/good.py").write_bytes((folder / "examples/weak.py").read_bytes())
    assert cli.main(["env", "check", str(folder), "--speed", "3"]) != 0
    assert "must beat" in capsys.readouterr().err


def test_judge_and_offline(folder, monkeypatch, capsys):
    job = json.loads((folder / "challenge.json").read_text())
    job["practice"][0]["rubric"] = [{"line": "test fixture", "points": 100}]
    (folder / "challenge.json").write_text(json.dumps(job))
    monkeypatch.setattr(env_check, "_play", lambda path, *args: ([], {"test": path.stem}))
    assert cli.main(["env", "check", str(folder)]) == 0
    assert "comparison skipped" in capsys.readouterr().out
    assert cli.main(["env", "check", str(folder), "--require-score"]) != 0
    Path("judge.py").write_text('import json, sys\nx=json.load(sys.stdin)\n'
                                'print(json.dumps({"score": 85 if x["run"]["test"] == "good" else 20}))\n')
    monkeypatch.setenv("PAI_ENV_JUDGE", f'"{sys.executable}" judge.py')
    assert cli.main(["env", "check", str(folder), "--require-score"]) == 0
    assert "good 85, weak 20" in capsys.readouterr().out
    Path("judge.py").write_text('print(\'{"score": 50}\')')
    assert cli.main(["env", "check", str(folder)]) != 0


def test_missing_inherited_field(folder, capsys):
    path = folder / "scene.json"
    scene = json.loads(path.read_text())
    del scene["place"]["light"]
    path.write_text(json.dumps(scene))
    assert cli.main(["env", "check", str(folder)]) != 0
    assert "scene.json: missing 'light'" in capsys.readouterr().err


def test_local_registration_is_explicit(folder, monkeypatch, tmp_path):
    from pai import environments

    assert "room/welcome-desk.ts" in (folder / "AGENTS.md").read_text(encoding="utf-8")
    assert not Path("welcome-desk").exists()
    other = tmp_path / "elsewhere"
    (other / "environments" / folder.name).mkdir(parents=True)
    monkeypatch.chdir(other)
    assert environments.resolve(folder.name)[1] == folder.resolve()
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"entries": {folder.name: {"info": {"name": folder.name}}}}))
    monkeypatch.setattr(environments, "INDEX", index)
    assert "folder" not in environments.catalog()["entries"][folder.name]
    folder.rename(tmp_path / "old")
    folder.mkdir()
    assert environments.created(folder.name) is None


def test_live_preview(folder, tmp_path, monkeypatch):
    import threading
    from types import SimpleNamespace
    from pai import env_cli, env_preview, testing

    pages = tmp_path / "pages"
    pages.mkdir()
    (pages / "index.html").write_text("<head></head>")
    monkeypatch.setattr(testing, "mirror_pages", lambda: pages)
    info = folder / "environment.json"
    info.write_text(json.dumps({"title": 'Desk"><script>'}))
    target = env_cli._viewer(folder, folder.name)
    assert "&lt;script&gt;" in (target / "index.html").read_text()
    assert not (target / "starter").exists()
    module = target / "local-room-welcome-desk.js"
    source = folder / "room/welcome-desk.ts"
    assert module.read_bytes() == source.read_bytes()
    scenes = []
    player = SimpleNamespace(file={"name": folder.name}, playing=True, scene=scenes.append,
                             bridge=SimpleNamespace(lock=threading.RLock()))
    preview = env_preview.Preview(target, player)
    source.write_text("// new module")
    preview.tick()
    assert module.read_bytes() != source.read_bytes()
    player.playing = False
    preview.tick()
    assert module.read_bytes() == source.read_bytes()
    assert not scenes
    scene = folder / "scene.json"
    saved = json.loads(scene.read_text())
    scene.write_text("{")
    preview.tick()
    assert json.loads((target / "preview.json").read_text())["error"]
    scene.write_text(json.dumps(dict(saved, title="Updated")))
    preview.tick()
    preview.tick()
    assert [s["title"] for s in scenes] == ["Updated"]
    assert not json.loads((target / "preview.json").read_text())["error"]
    env_cli._viewer(folder, "other")
    assert not module.exists()
    assert "pai-local-room" not in (target / "index.html").read_text()


@pytest.mark.skipif(sys.platform == "win32", reason="creating symlinks can require developer mode")
def test_reject_builder_symlink(folder, tmp_path):
    from pai import env_preview

    source = folder / "room/welcome-desk.ts"
    source.unlink()
    source.symlink_to(folder / "starter/main.py")
    with pytest.raises(ValueError, match="regular file"):
        env_preview.select(folder, folder.name, tmp_path)


def test_agent_guide_practice(folder):
    import re

    guide = (folder / "AGENTS.md").read_text(encoding="utf-8")
    practice, goals = map(json.loads, re.findall(r"```json\n(.*?)\n```", guide, re.S))
    assert [goal["topic"] for goal in goals] == ["voice/said", "light/drawn", "world/contact"]
    challenge = folder / "challenge.json"
    data = json.loads(challenge.read_text())
    data["practice"][0] = practice
    challenge.write_text(json.dumps(data))
    assert cli.main(["env", "check", str(folder), "--require-score", "--speed", "3"]) == 0


def test_generated_guest_and_two_inputs(folder):
    import re

    scene = json.loads((folder / "scene.json").read_text())
    guest, = scene["place"]["people"]
    assert guest["at"] in scene["place"]["spots"] and guest["at"] != "away"
    guide = (folder / "AGENTS.md").read_text(encoding="utf-8")
    program, = re.findall(r"```python\n(.*?)\n```", guide, re.S)
    # The guide's sweep is a snippet for an already connected program.
    import textwrap
    example = folder / "examples/good.py"
    example.write_text(example.read_text() + textwrap.indent(program, "            ") + "\n", encoding="utf-8")
    challenge = folder / "challenge.json"
    data = json.loads(challenge.read_text())
    moment = data["practice"][0]
    moment["steps"].insert(2, dict(at=2.1, do="say", who=guest["id"], text="Is it open?", takes=1.5))
    challenge.write_text(json.dumps(data))
    assert cli.main(["env", "check", str(folder), "--require-score", "--speed", "3"]) == 0


def test_cold_start_does_not_miss_first_request(folder):
    example = folder / "examples/good.py"
    example.write_text("import time\ntime.sleep(1.6)\n" + example.read_text())
    assert cli.main(["env", "check", str(folder), "--speed", "5", "--require-score"]) == 0


def test_generate_robot_metadata(folder):
    info = json.loads((folder / "environment.json").read_text())
    assert (info["robot"], info["scored_by"]) == ("lamp", "goals")
    from pai import robots
    with robots.registry() as db:
        robots.add(db, "reachy-mini", "desk")
    assert cli.main(["env", "new", "guide-bot", "--robot", "desk"]) == 0
    info = json.loads((folder.parent / "guide-bot/environment.json").read_text())
    assert info["robot"] == "reachy-mini" and info["scored_by"] == "goals"
    assert cli.main(["env", "new", "bad-bot", "--robot", "../bad"]) != 0
