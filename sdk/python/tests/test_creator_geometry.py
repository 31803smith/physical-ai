import pytest

from pai import env_reach, env_render, env_room
from pai.dj_physics import _model


def test_object_limits_explain_fix():
    for fixed, loose in [(0, 1), (129, 1), (2, 13)]:
        with pytest.raises(ValueError, match=f"{fixed} fixed and {loose} loose.*kit.decor"):
            _model(dict(solids=[{}] * fixed, loose=[{}] * loose), {})


def test_reach_and_overlap():
    spec = env_room.starter_world()
    assert env_reach.placement_warnings(spec) == []
    cup = spec["loose"][0]
    cup["size"][1], cup["position"][1] = .18, .09
    assert "cup starts inside" in env_reach.placement_warnings(spec)[0]
    cup["position"][0] = 1
    assert "cup appears out of reach" in env_reach.placement_warnings(spec)[0]


def test_bad_draw_not_cached(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    folder = tmp_path.resolve() / "local"
    (folder / "room").mkdir(parents=True)
    for rel in ("scene.json", "challenge.json", "environment.json", "room/local.ts"):
        (folder / rel).write_text("{}")
    monkeypatch.setattr(env_render.testing, "mirror_pages", lambda: tmp_path)

    def broken(*args, **kwargs):
        raise ValueError("syntax error")

    monkeypatch.setattr(env_render, "check", broken)
    cache, token = env_render._stamp(folder)
    with pytest.raises(ValueError, match="syntax error.*pai env check"):
        env_render.ensure_opening(folder, {}, {}, {})
    assert not cache.exists()
    cache.parent.mkdir(parents=True)
    cache.write_bytes(token.encode())
    env_render.ensure_opening(folder, {}, {}, {})
    (folder / "room/local.ts").write_text("edited")
    with pytest.raises(ValueError, match="syntax error"):
        env_render.ensure_opening(folder, {}, {}, {})
