import json
from pathlib import Path

import pytest

from pai import env_room


@pytest.fixture
def fork(tmp_path):
    folder = tmp_path / "terrace"
    folder.mkdir()
    (folder / "environment.json").write_text('{"music":"club","remix_of":"dj-club"}')
    (folder / "physics.json").write_text(json.dumps(env_room.starter_world()))
    return folder


def report(*parts):
    return {"geometry": {"frame": {"anchor": "centre"}, "kitSolids": list(parts)}}


def chair():
    return dict(id="seat", part="chair", shape="box", position=[1, -.7, -2],
                size=[.5, .9, .5], quaternion=[0, 0, 0, 1])


def test_merge_update_remove_and_preserve_authored_bodies(fork):
    path = fork / "physics.json"
    before = path.read_bytes()
    original = json.loads(before)
    env_room.export(fork, report())
    assert path.read_bytes() == before
    seat = chair()
    drink = dict(chair(), id="lemonade", mass=.15)
    draft = report(seat, drink)
    assert "lemonade" in env_room.fork_warnings(fork, draft)[0]
    result = env_room.export(fork, draft)
    assert result["solids"][:-1] == original["solids"]
    assert result["loose"][:-1] == original["loose"]
    assert not env_room.fork_warnings(fork, draft)
    saved = path.read_bytes()
    env_room.export(fork, draft)
    assert path.read_bytes() == saved
    seat["position"][0] = 1.7
    assert "seat" in env_room.fork_warnings(fork, draft)[0]
    result = env_room.export(fork, report(seat))
    assert result["loose"] == original["loose"]
    assert result["solids"][-1]["position"][0] == 1.7
    assert env_room.export(fork, report()) == original


def test_collision_and_old_viewer_never_replace_world(fork):
    path = fork / "physics.json"
    before = path.read_bytes()
    for data in (report(dict(chair(), id="cup")), {"geometry": {"frame": {"anchor": "centre"}}}):
        with pytest.raises(ValueError):
            env_room.export(fork, data)
        assert path.read_bytes() == before


def test_original_is_read_only(tmp_path):
    with pytest.raises(ValueError, match="Fork FILAMENT"):
        env_room.export(tmp_path / "dj-club", report())
