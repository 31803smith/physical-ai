"""Environment data, the first download, and the local program lifecycle."""
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen

import pytest

from pai import __version__, cli, environments, sim_background, sim_files


def test_environment_help_identifies_the_running_sdk(capsys):
    with pytest.raises(SystemExit) as done:
        cli.main(["env", "--help"])
    assert done.value.code == 0
    assert f"physical-ai-sdk {__version__}" in capsys.readouterr().out


def test_wheel_download_is_pinned_verified_and_cached(tmp_path, monkeypatch):
    index = tmp_path / "index.json"
    digest = hashlib.sha256(b"practice").hexdigest()
    index.write_text(json.dumps({"revision": "abc", "entries": {"sample": {
        "info": {"name": "sample"}, "files": {"starter/main.py": digest}}}}))
    monkeypatch.setattr(environments, "INDEX", index)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    calls = []

    def download(url, timeout):
        calls.append(url)
        return io.BytesIO(b"practice")

    monkeypatch.setattr(environments, "urlopen", download)
    _, folder = environments.resolve("sample")
    environments.resolve("sample")
    assert calls == [environments.RAW + "/abc/environments/sample/starter/main.py"]
    path = folder / "starter/main.py"
    path.write_bytes(b"corrupted")
    monkeypatch.setattr(environments, "urlopen", lambda *a, **kw: io.BytesIO(b"wrong"))
    with pytest.raises(ValueError, match="did not match"):
        environments.resolve("sample")
    assert path.read_bytes() == b"corrupted"


def test_open_reopen_test_and_failed_program(tmp_path, monkeypatch, capsys):
    # A tiny practice scene keeps this test independent of the full viewer build.
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[1] / "src"))
    monkeypatch.setenv("ROBOT", "not-a-real-lamp.invalid")
    monkeypatch.chdir(tmp_path)
    from pai import env_new
    monkeypatch.setattr(env_new, "bundled", lambda name: name == "sample")
    root = tmp_path / "fixture"
    (root / "starter").mkdir(parents=True)
    (root / "room").mkdir()
    (root / "room/test.webp").write_bytes(b"texture")
    (root / "picture.jpg").write_bytes(b"picture")
    (root / "environment.json").write_text('{"name":"sample"}')
    scene = dict(sim_files.catalog()["open-office"], name="sample", moments=[])
    (root / "scene.json").write_text(json.dumps(scene))
    practice = dict(name="hello", title="Hello", lasts=1, steps=[], variants=[{"lasts": 0.5}])
    (root / "challenge.json").write_text(json.dumps({"practice": [practice]}))
    (root / "starter/main.py").write_text("import os, pai\npai.connect().close()\nassert os.environ['ROBOT'].startswith('127.0.0.1:')\n")
    monkeypatch.setattr(environments, "resolve", lambda name: (dict(title="Sample", teaser="A sample", version="1", name=name), root))
    try:
        assert cli.main(["env", "open", "sample", "--json"]) == 0
        url = json.loads(capsys.readouterr().out)["viewer"].split("?")[0]
        for asset, content in (("sample.jpg", b"picture"), ("test.webp", b"texture")):
            with urlopen(url + "mirror/rooms/" + asset, timeout=3) as response:
                assert response.read() == content
        program = tmp_path / "sample/main.py"
        program.write_text(program.read_text() + "open('ran', 'w').close()\n")
        assert cli.main(["env", "open", "sample", "--no-open"]) == 0
        monkeypatch.chdir(program.parent)
        assert cli.main(["env", "test", "--variation", "1"]) == 0
        assert Path("ran").exists()
        assert "No official score" in capsys.readouterr().out
        program.write_text("raise SystemExit(7)\n")
        assert cli.main(["env", "test"]) == 1
        assert "status 7" in capsys.readouterr().err
    finally:
        sim_background.stop()


def test_guide_uses_only_public_criteria():
    from pai.env_output import guide

    text = guide("Test", [dict(title="Take a photo", problem="Get everyone in frame.",
                               rubric=[dict(say="Wait for smiles", line="internal")],
                               goals=[dict(say="fallback")])])
    assert "Get everyone in frame." in text and "Wait for smiles" in text
    assert "internal" not in text and "fallback" not in text
    assert all(command in text for command in ("pai env test", "pai login", "pai env submit"))


def test_practice_output_and_repeat(tmp_path, monkeypatch, capfd):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[1] / "src"))
    monkeypatch.chdir(tmp_path)
    from pai import env_new
    monkeypatch.setattr(env_new, "bundled", lambda name: name == "sample")
    root = tmp_path / "fixture"
    (root / "starter").mkdir(parents=True)
    (root / "room").mkdir()
    (root / "picture.jpg").write_bytes(b"picture")
    (root / "environment.json").write_text('{"name":"sample"}')
    scene = dict(sim_files.catalog()["open-office"], name="sample", moments=[])
    (root / "scene.json").write_text(json.dumps(scene))
    practice = dict(name="a", title="First", problem="A", lasts=2, steps=[],
                    goals=[dict(say="Send a message", topic="messages/send"),
                           dict(say="Take a photo", topic="photo/take")],
                    variants=[dict(title="Second", problem="B")])
    (root / "challenge.json").write_text(json.dumps({"practice": [practice]}))
    (root / "starter/main.py").write_text('''import pai
with pai.connect():
    with pai.subscribe("alarm/set", lambda _: None):
        print("cue 4: ", end="", flush=True)
        pai.publish("new/event", {"item": 1})
        pai.publish("new/event", {"item": 2})
        pai.publish("voice/volume", {"level": "whisper"}, latest=True)
        glow = pai.light("red", 4, seconds=30, wait=False)
        pai.flush()
        with pai.listen("sim/stage") as stages:
            for stage in stages:
                if stage["playing"]:
                    print("Second Wind", flush=True)
                    pai.publish("messages/send", {"text": "arrived"})
                    pai.flush()
                    break
        pai.gesture("nod", wait=False)
        pai.move([[0]*5, [0,0,5,0,0], [0]*5], step_ms=800, name="turn", wait=False)
        pai.sleep(30)
''')
    monkeypatch.setattr(environments, "resolve", lambda name: (dict(title="Sample", teaser="A sample", version="1", name=name), root))
    try:
        assert cli.main(["env", "open", "sample", "--no-open"]) == 0
        assert "Practice only" in capfd.readouterr().out
        monkeypatch.chdir("sample")
        problem = Path("PROBLEM.md").read_text()
        assert "Practice only" in problem and "Second" in problem and "Send a message" in problem
        assert cli.main(["env", "test", "--variation", "1"]) == 0
        out, err = capfd.readouterr()
        assert "no topic" not in err and "did you mean" not in err
        assert "--variation 0" in out and "--variation 1" in out and "Practice  1 · Second" in out
        assert out.index('new/event  {"item": 1}') < out.index('new/event  {"item": 2}')
        assert "cue 4: Second Wind" in out.splitlines()
        assert "light/drawn  red" in out and "voice/volume" in out
        assert "body/gesture  nod began" in out and "body/move  turn began" in out
        assert "met  Send a message" in out and "missed  Take a photo" in out
        Path("main.py").write_text('''import pai
with pai.connect():
    assert pai.latest("voice/volume", timeout=0.25) is None
    assert pai.latest("light/drawn")["colour"] != "red"
''')
        assert cli.main(["env", "test", "--json"]) == 0
        out, err = capfd.readouterr()
        assert "voice/volume" not in out and "red" not in out and "no topic" not in err
        rows = [json.loads(line) for line in out.splitlines()]
        assert [r["event"] for r in rows][-3:] == ["missed", "missed", "Finished"]
        assert "0/2 goals met." in rows[-1]["message"]

        # A passive event recorder can pass with zero actions. It is not a score.
        practice["goals"] = [dict(say="Recorded tickets", topic="shop/ticket", count=[0, 50])]
        practice["variants"][0]["rubric"] = ["Help the customer"]
        (root / "challenge.json").write_text(json.dumps({"practice": [practice]}))
        assert cli.main(["env", "test", "--variation", "1", "--json"]) == 0
        out, err = capfd.readouterr()
        assert "Recorded tickets" not in out and "goals met" not in out
        assert "Rubric not evaluated." in out and "No official score." in out
    finally:
        sim_background.stop()


def test_notes_refresh_without_overwriting_user_edits(tmp_path):
    from pai.env_output import write_guide

    marker = tmp_path / ".pai-env.json"
    brief = tmp_path / "PROBLEM.md"
    notes = tmp_path / "NOTES.md"
    items = [dict(title="Practice")]

    def refresh():
        digest = write_guide(tmp_path, marker, "Example", items)
        marker.write_text(json.dumps({"guide_sha256": digest}))

    refresh()
    notes.write_text("## Notes\n\nRemember **the gate**.")
    refresh()
    assert notes.read_text() in brief.read_text()
    brief.write_text("My own notes")
    refresh()
    assert brief.read_text() == "My own notes"


def test_default_list_keeps_local_projects_and_all_restores_hidden_rooms(monkeypatch, capsys):
    from pai import env_cli

    monkeypatch.setattr(env_cli, "HIDDEN_ENVIRONMENTS", {"photo-booth"})
    names = ["dj-club", "photo-booth", "my-club"]
    entries = {name: {"info": dict(name=name, title=name, teaser="Try it", scored_by="goals")}
               for name in names}
    monkeypatch.setattr(environments, "catalog", lambda: {"entries": entries})
    assert cli.main(["env", "ls"]) == 0
    assert [row.split()[0] for row in capsys.readouterr().out.splitlines()] == ["dj-club", "my-club"]
    for flags, expected in [([], ["dj-club", "my-club"]), (["--all"], names)]:
        assert cli.main(["env", "ls", "--json", "--robot", "lamp", *flags]) == 0
        assert [row["name"] for row in json.loads(capsys.readouterr().out)] == expected
    assert "photo-booth" in environments.catalog()["entries"]


def test_scoring_labels(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PAI_ENVIRONMENTS", str(tmp_path))
    for name, practice in [("desk", [{"goals": []}]), ("booth", [{"rubric": ["photo"]}])]:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "environment.json").write_text(json.dumps(dict(name=name, title=name, teaser="Try it")))
        (folder / "challenge.json").write_text(json.dumps(dict(practice=practice)))
    assert cli.main(["env", "ls"]) == 0
    output = capsys.readouterr().out
    assert "desk  [practice only]" in output and "booth  [scored]" in output
    assert cli.main(["env", "ls", "--json"]) == 0
    assert {e["name"]: e["scored"] for e in json.loads(capsys.readouterr().out)} == {"desk": False, "booth": True}


def test_installed_catalog_and_developer_override(tmp_path, monkeypatch, capsys):
    index = tmp_path / "environments.json"
    info = dict(name="sample", title="Sample", teaser="A local example", scored=True)
    index.write_text(json.dumps(dict(revision="abc", entries={"sample": dict(info=info, files={})})))
    monkeypatch.setattr(environments, "INDEX", index)
    monkeypatch.delenv("PAI_ENVIRONMENTS", raising=False)
    monkeypatch.setattr(environments, "urlopen", lambda *_a, **_kw: pytest.fail("listing must be offline"))
    assert cli.main(["env", "ls", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == [dict(info, robot="lamp", robots=["lamp"], scored_by="judge")]
    monkeypatch.setenv("PAI_ENVIRONMENTS", str(tmp_path))
    assert environments.catalog()["entries"] == {}
    monkeypatch.setenv("PAI_ENVIRONMENTS", "relative")
    with pytest.raises(ValueError, match="absolute"):
        environments.catalog()
    monkeypatch.delenv("PAI_ENVIRONMENTS")
    with pytest.raises(ValueError, match="Unknown environment"):
        environments.resolve("../sample")


def test_local_copy_of_pinned_revision_works_offline_after_first_open(tmp_path, monkeypatch):
    revision = "a" * 40
    root = tmp_path / "raw"
    original = root / revision / "environments" / "sample"
    (original / "starter").mkdir(parents=True)
    contents = {"starter/main.py": b"pass", "NOTES.md": b"Try a different angle."}
    files = {}
    for rel, body in contents.items():
        (original / rel).write_bytes(body)
        files[rel] = hashlib.sha256(body).hexdigest()
    index = tmp_path / "environments.json"
    index.write_text(json.dumps({"revision": revision, "entries": {
        "sample": {"info": {"name": "sample"}, "files": files}}}))
    monkeypatch.setattr(environments, "INDEX", index)
    monkeypatch.setattr(environments, "RAW", root.as_uri())
    monkeypatch.delenv("PAI_ENVIRONMENTS", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    _, folder = environments.resolve("sample")
    assert folder == tmp_path / "cache" / "physical-ai" / "environments" / revision / "sample"
    root.rename(tmp_path / "offline")
    assert environments.resolve("sample")[1] == folder
    assert all((folder / rel).read_bytes() == body for rel, body in contents.items())


def test_missing_pinned_environment_reports_revision(tmp_path, monkeypatch):
    from urllib.error import HTTPError

    def missing(url, timeout):
        raise HTTPError(url, 404, "Not Found", {}, None)

    monkeypatch.setattr(environments, "urlopen", missing)
    url = f"{environments.RAW}/abc123/environments/sample/main.py"
    with pytest.raises(ValueError, match="abc123/environments/sample/main.py"):
        environments._fetch(url, tmp_path / "main.py", "unused")
    assert not (tmp_path / "main.py").exists()

def test_robot_filter_and_unsupported_simulator(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PAI_ENVIRONMENTS", str(tmp_path))
    for name, robot, rule in (("bell", "lamp", "goals"), ("race", "unitree-go2w", "time")):
        room = tmp_path / name
        room.mkdir()
        (room / "environment.json").write_text(json.dumps(
            dict(name=name, title=name, teaser="Try", robot=robot, scored_by=rule)))
    assert cli.main(["env", "ls", "--robot", "lamp"]) == 0
    output = capsys.readouterr().out
    assert "lamp" in output and "race" not in output
    assert cli.main(["env", "ls", "--json"]) == 0
    row, = (x for x in json.loads(capsys.readouterr().out) if x["name"] == "race")
    assert row["robot"] == "unitree-go2w" and row["scored_by"] == "time"
    assert cli.main(["env", "open", "race", "--no-open"]) != 0
    assert "cannot simulate unitree-go2w yet" in capsys.readouterr().err


def test_built_index_fetches_metadata_for_cold_practice(tmp_path, monkeypatch):
    import runpy
    import shutil
    import subprocess
    import tarfile
    import setuptools

    revision = "b" * 40
    raw = tmp_path / "raw"
    repo = raw / revision
    source = repo / "environments" / "sample"
    (source / "starter").mkdir(parents=True)
    files = {
        "environment.json": b'{"name":"sample","music":"club","physics":"mujoco"}',
        "scene.json": b'{"name":"sample","scene":1}',
        "challenge.json": b'{"practice":[{"name":"set","lasts":8}]}',
        "physics.json": b'{"solids":[],"loose":[]}',
        "starter/main.py": b"pass",
        "picture.jpg": b"cover",
    }
    for path, body in files.items():
        (source / path).write_bytes(body)
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as bundle:
        bundle.add(source, arcname="environments/sample")
    sdk = repo / "sdk/python"
    sdk.mkdir(parents=True)
    setup = shutil.copy(Path(__file__).resolve().parents[1] / "setup.py", sdk)
    # Editable builds can skip copying package files into build_lib.
    index = tmp_path / "build-lib" / "pai" / "environments.json"
    with monkeypatch.context() as build:
        build.setattr(setuptools, "setup", lambda **kwargs: None)
        build.setattr(subprocess, "check_output", lambda args, **kw:
                      revision if args[1] == "rev-parse" else archive.getvalue())
        runpy.run_path(setup)["environment_index"](index)
    monkeypatch.setattr(environments, "INDEX", index)
    monkeypatch.setattr(environments, "RAW", raw.as_uri())
    monkeypatch.delenv("PAI_ENVIRONMENTS", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    _, folder = environments.resolve("sample")
    assert (folder / "environment.json").read_bytes() == files["environment.json"]
    scene, *_ = environments.practice(folder, "sample", 0)
    assert scene["music"] == "club" and scene["physics"] == {"solids": [], "loose": []}


@pytest.mark.parametrize("online", [True, False])
def test_misspelled_club_suggests_known_id_before_trust(monkeypatch, capsys, tmp_path, online):
    from pai import env_publish

    def get(path, most):
        if not online:
            raise env_publish.Unreachable("no connection")

    monkeypatch.setattr(env_publish, "_get", get)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(environments, "catalog", lambda: {"entries": {"dj-club": {}}})
    assert cli.main(["env", "open", "dj-clb", "--json"]) == 2
    message = json.loads(capsys.readouterr().out)["error"]
    assert "dj-club" in message and "--trust" not in message


def test_only_variation_suggests_omitting_flag(tmp_path):
    (tmp_path / "scene.json").write_text('{"name":"solo","scene":1}')
    (tmp_path / "environment.json").write_text('{"name":"solo","robot":"lamp"}')
    (tmp_path / "challenge.json").write_text('{"practice":[{"name":"set"}]}')
    with pytest.raises(ValueError, match="Omit --variation"):
        environments.practice(tmp_path, "solo", 25)
