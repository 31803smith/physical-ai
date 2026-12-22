"""Check the bundled comedy room and authoring tools."""
import json
from pathlib import Path
import shutil
from types import SimpleNamespace


from pai import env_preview, env_room, environments, sim_files


def source(name):
    return Path(__file__).resolve().parents[3] / "environments" / name


def test_only_metadata_selects_comedy(tmp_path):
    for name, expected in (("comedy-club", True), ("dj-club", False)):
        folder = tmp_path / name
        shutil.copytree(source(name), folder)
        scene = environments.read(folder / "scene.json")
        scene["comedy"] = not expected
        (folder / "scene.json").write_text(json.dumps(scene))
        scene, moment, facts, _ = environments.practice(folder, name, 0)
        assert bool(sim_files.load(scene, sim_files.catalog()).get("comedy")) == expected
        assert (scene.get("music") == "club") != expected
        assert scene["physics"]["loose"]
        if expected:
            assert moment["lasts"] == 300 and facts["topic"]


def test_compiled_room_supplies_kit_without_local_js(tmp_path, monkeypatch):
    monkeypatch.setattr(environments, "created", lambda name: None)
    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "index.html").write_text("<head></head>")
    env_preview.select(source("comedy-club"), "comedy-club", stage)
    page = (stage / "index.html").read_text()
    assert 'data-compiled="true"' in page and 'data-comedy="true"' in page
    assert 'data-music="club"' not in page and 'data-palette=' in page
    assert not list(stage.glob("local-room-*.js"))


def test_export_preserves_manual_bodies(tmp_path):
    folder = tmp_path / "comic"
    folder.mkdir()
    for name in ("physics.json", "environment.json"):
        shutil.copyfile(source("comedy-club") / name, folder / name)
    before = (folder / "physics.json").read_bytes()
    geometry = {"frame": {"anchor": "centre"}, "kitSolids": [], "solids": [{"id": "decoration"}]}
    env_room.export(folder, {"geometry": geometry})
    assert (folder / "physics.json").read_bytes() == before


def test_audience_guard():
    from pai import reachy_body
    player = SimpleNamespace(file={"comedy": True}, scene=None)
    bridge = SimpleNamespace(services={}, add_topic=lambda *a, **kw: None, refused_publish=lambda client, topic: "reserved" if topic == "sim/stage" else None)
    reachy_body.install(bridge, player)
    client = SimpleNamespace(trusted=False)
    for topic in ("crowd/laughter", "crowd/mood"):
        assert bridge.refused_publish(client, topic)
        assert not bridge.refused_publish(SimpleNamespace(trusted=True), topic)
    assert not bridge.refused_publish(client, "comedy/sound")
    assert bridge.refused_publish(client, "sim/stage") == "reserved"
    player.file = {}
    assert not bridge.refused_publish(client, "crowd/mood")
