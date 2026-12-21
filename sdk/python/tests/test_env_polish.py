import json
import os
from pathlib import Path

import pytest

from pai import cli, env_render, env_room
from pai.sim_goals import Goal


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("HOME", str(tmp_path))
    catalog = Path(__file__).resolve().parents[3] / "environments"
    if not catalog.is_dir():
        catalog = tmp_path / "catalog"
        catalog.mkdir()
    monkeypatch.setenv("PAI_ENVIRONMENTS", str(catalog))
    return tmp_path / "environments"


def test_queue_before_start(workspace):
    if not (Path(os.environ["PAI_ENVIRONMENTS"]) / "dj-club").is_dir():
        pytest.skip("FILAMENT catalog integration")
    assert cli.main(["env", "new", "dance", "--from", "dj-club"]) == 0
    job = json.loads((workspace / "dance/challenge.json").read_text(encoding="utf-8"))
    scene = json.loads((workspace / "dance/scene.json").read_text(encoding="utf-8"))
    nadia = next(person for person in scene["place"]["people"] if person["id"] == "nadia")
    assert nadia["at"] == "request-left"
    assert job["practice"][0]["start"]["nadia"]["at"] == "request"
    specs = job["practice"][0]["goals"]
    assert len(specs) == 6
    for cue, spec in enumerate(specs, 1):
        start = 5 + (cue - 1) * 30
        for offset, expected in ((-.01, "met"), (0, "missed"), (.01, "missed")):
            goal = Goal(spec, 202)
            goal.observe(start + offset, "music/play", {"cue": cue})
            assert goal.result(202, {})["status"] == expected


def test_maya_and_cup(workspace):
    assert cli.main(["env", "new", "desk"]) == 0
    folder = workspace / "desk"
    place = json.loads((folder / "scene.json").read_text())["place"]
    assert place["people"][0]["at"] == "visitor"
    first = json.loads((folder / "challenge.json").read_text(encoding="utf-8"))["practice"][0]
    assert [step["do"] for step in first["steps"]] == ["walk", "say", "event", "wave"]
    assert first["steps"][2]["topic"] == "desk/bell"
    assert env_room.starter_world()["loose"][0]["id"] == "cup"


def test_picture_requires_valid_capture(tmp_path):
    from PIL import Image
    path = tmp_path / "picture.jpg"
    path.write_bytes(b"existing")
    with pytest.raises(OSError):
        env_render._save_picture(tmp_path, b"bad")
    assert path.read_bytes() == b"existing"
    other = tmp_path / "other.jpg"
    Image.new("RGB", (1280, 720)).save(other)
    env_render._save_picture(tmp_path, other.read_bytes())
    assert path.read_bytes() == other.read_bytes()
