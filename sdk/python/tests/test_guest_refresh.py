"""Tests for frozen arrivals and Windows server teardown in the creator checker."""
from types import SimpleNamespace

import pytest

from pai import env_render, testing


def test_refresh_stalled_stage_once_guests_are_late(monkeypatch):
    elapsed = 0
    refreshes = []

    def sleep(delta):
        nonlocal elapsed
        elapsed += delta

    def poll(*args, **kwargs):
        state = dict(place="desk", drawn="desk", geometry="ok", people=["maya"] if refreshes else [])
        if elapsed < 55:
            state.update(loading=True, drawn=None)
        return {"result": {"value": state}}

    monkeypatch.setattr(env_render, "time", SimpleNamespace(monotonic=lambda: elapsed, sleep=sleep))
    monkeypatch.setattr(env_render, "_call", poll)
    assert env_render._wait(None, "desk", {"maya"}, refresh=lambda: refreshes.append(elapsed)) == "ok"
    assert 55 <= elapsed < 56
    assert 1 <= len(refreshes) <= 28


@pytest.mark.parametrize("closed,fd,code", [(True, -1, 10038), (False, -1, 10038),
                                            (True, 4, 10038), (True, -1, 10054)])
def test_only_closed_listener_during_shutdown_is_expected(closed, fd, code):
    def serve():
        error = OSError("select failed")
        error.winerror = code
        raise error

    server = SimpleNamespace(serve_forever=serve, socket=SimpleNamespace(fileno=lambda: fd))
    bridge = SimpleNamespace(_closed=SimpleNamespace(is_set=lambda: closed), _server=server)
    if closed and fd == -1 and code == 10038:
        testing.FakeBridge._serve(bridge)
    else:
        with pytest.raises(OSError, match="select failed"):
            testing.FakeBridge._serve(bridge)
