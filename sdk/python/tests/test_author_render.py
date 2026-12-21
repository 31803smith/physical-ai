import json
from pathlib import Path

import pytest

from pai import env_render, env_check, env_replay


def test_creator_files_and_loose_names(tmp_path):
    folder = tmp_path / "my-place"
    (folder / "room").mkdir(parents=True)
    (folder / "environment.json").write_text('{"physics":"mujoco"}')
    (folder / "room/my-place.ts").write_text('import { crowd } from "./my-place-crowd";')
    for name in ("CLAUDE.md", "AGENTS.md", "physics.json", "room/my-place-crowd.ts"):
        assert env_check._allowed(Path(name), folder)
    assert not env_check._allowed(Path("extra.json"), folder)
    path = folder / "physics.json"
    path.write_text('{"loose":[{"id":"parcel"}]}')
    assert env_render._loose(folder) == ["parcel"]
    path.write_text('{"loose":[{"id":"parcel"},{"id":"parcel"}]}')
    with pytest.raises(ValueError, match="unique"):
        env_render._loose(folder)


def test_require_rendered_loose_mesh(monkeypatch):
    state = dict(place="my-place", drawn="my-place", people=["nora"], loose=[])
    monkeypatch.setattr(env_render, "_call", lambda *a, **kw: {"result": {"value": state}})
    monkeypatch.setattr(env_render.time, "sleep", lambda _: None)
    clock = iter(range(200))
    monkeypatch.setattr(env_render.time, "monotonic", lambda: next(clock))
    with pytest.raises(ValueError, match="parcel"):
        env_render._wait(None, "my-place", {"nora"}, ["parcel"])
    state.update(loose=["parcel"], geometry="checked")
    assert env_render._wait(None, "my-place", {"nora"}, ["parcel"]) == "checked"


def test_remix_replays_only_physics_and_show_topics(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".pai-env.json").write_text('{"name":"my-club"}')
    (tmp_path / "runs").mkdir()
    frame = dict(t=0, objects=[dict(id="parcel", position=[1,2,3], quaternion=[0,0,0,1])])
    cues = [dict(t=1, topic=topic, value={}) for topic in ("music/now", "world/contact", "custom/private")]
    data = dict(environment="my-club", elapsed_s=3, physics=[frame], timeline=cues)
    (tmp_path / "runs/last.json").write_text(json.dumps(data))
    _, view = env_replay.recording("last")
    assert view["physics"] == [frame]
    assert view["show"] == cues[:2]
