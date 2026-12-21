"""Run against the installed creator wheel with the staged FILAMENT example."""
from contextlib import closing
import json
import shutil
import sys
from types import SimpleNamespace

import pytest
from pai import environments, sim_scenes, testing


@pytest.mark.parametrize("physics,music", [(False,False),(True,False),(False,True),(True,True)])
def test_independent_folder_switches(tmp_path, physics, music, club_folder):
    source = club_folder
    name = "second-set"
    folder = tmp_path/name
    folder.mkdir()
    def write(filename, obj):
        (folder/filename).write_text(json.dumps(obj), encoding="utf-8")
    info = dict(name=name, remix_of="dj-club")
    if physics:
        if sys.version_info >= (3, 14):
            pytest.importorskip("mujoco")
        info["physics"] = "mujoco"
        shutil.copyfile(source/"physics.json", folder/"physics.json")
    if music:
        info["music"] = "club"
    write("environment.json", info)
    # Copied scene data and attribution must not override the new folder.
    write("scene.json", dict(environments.read(source/"scene.json"), name=name, music="club", physics={}))
    write("challenge.json", dict(environments.read(source/"challenge.json"), room=name))
    scene, moment, facts, _ = environments.practice(folder, name, 0)
    assert ("physics" in scene) == physics
    assert ("music" in scene) == music
    with closing(testing.lamp_bridge(record=False)) as bridge:
        testing.FakeBody(bridge)
        testing.FakeRing(bridge)
        testing.seed_catalog(bridge)
        player = sim_scenes.Player(bridge, lambda _: None, lambda: 0.)
        player.scene(scene)
        bridge.emit("sim/facts", facts, keep=True)
        assert (player.physics is not None) == physics
        player.local_practice = True
        player.play(dict(moment=moment["name"]))
        assert (player.deck is not None) == music
        player.local_practice = False
        player.play(dict(moment=moment["name"]))
        assert player.deck is None


def test_fixed_scenery_only(club_folder):
    if sys.version_info >= (3, 14):
        pytest.importorskip("mujoco")
    from pai.dj_physics import Club

    world = environments.read(club_folder / "physics.json")
    world["loose"] = []
    with closing(testing.lamp_bridge(record=False)) as bridge:
        testing.FakeBody(bridge)
        bridge.add_topic("world/poses", kind="latest")
        club = Club(bridge, world)
        club.reset(starting=True)
        assert club.model.nu == 5
        assert bridge.kept["world/poses"]["objects"] == []
        for invalid in (None, {}, "cup", [None] * 13):
            with pytest.raises(ValueError, match="physics.json"):
                Club(bridge, dict(world, loose=invalid))


def test_missing_physics_only_blocks_simulation(tmp_path, monkeypatch, capsys):
    from pai import cli

    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(sys.modules, "mujoco", None)
    monkeypatch.setattr(environments, "sys", SimpleNamespace(version_info=(3, 14)))
    info = {"name": "dj-club", "title": "FILAMENT", "physics": "mujoco"}
    monkeypatch.setattr(environments, "created", lambda name: tmp_path.resolve())
    monkeypatch.setattr(environments, "resolve", lambda name: (info, tmp_path))
    (tmp_path / "challenge.json").write_text('{"practice":[{"name":"set"}]}')
    message = ("FILAMENT needs physics (MuJoCo), which has no build for Python 3.14 yet. "
               "Use Python 3.10 to 3.13.")
    environments.require_physics({"name": "photo-booth"})
    assert cli.main(["env", "open", "dj-club", "--no-open"]) != 0
    assert capsys.readouterr().err.splitlines() == ["pai: " + message]
    (tmp_path / ".pai-env.json").write_text('{"name":"dj-club","robot":"127.0.0.1:8765"}')
    (tmp_path / "main.py").write_text("pass")
    assert cli.main(["env", "test"]) != 0
    assert capsys.readouterr().err.splitlines() == ["pai: " + message]
