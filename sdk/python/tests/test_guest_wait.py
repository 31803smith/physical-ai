"""Slow WebGL must still draw each guest and confirm the result."""
from types import SimpleNamespace

import pytest
from pai import env_render


@pytest.mark.parametrize("arrival", [88, 89.7, None])
def test_cold_room_and_delayed_guest(monkeypatch, arrival):
    elapsed = 0

    def tick(delta):
        nonlocal elapsed
        elapsed = round(elapsed + delta, 2)

    def poll(*args, **kwargs):
        if elapsed < 44.9:
            elapsed_to_load = 44.9 - elapsed
            tick(elapsed_to_load)
        state = dict(place="desk", drawn="desk", geometry="ok",
                     people=["maya"] if arrival and elapsed >= arrival else [])
        return {"result": {"value": state}}

    monkeypatch.setattr(env_render, "time", SimpleNamespace(monotonic=lambda: elapsed, sleep=tick))
    monkeypatch.setattr(env_render, "_call", poll)
    if arrival:
        assert env_render._wait(None, "desk", {"maya"}) == "ok"
    else:
        with pytest.raises(ValueError, match="maya"):
            env_render._wait(None, "desk", {"maya"})
    assert elapsed < (182 if getattr(env_render, "_WINDOWS", False) else 92)
