"""Creator render checks should leave ordinary practice and other browsers alone."""
from types import SimpleNamespace
from unittest.mock import Mock
import subprocess

import pytest

from pai import env_render


@pytest.mark.parametrize("fails", [True, False])
def test_only_final_pose_published_during_manual_jump(fails):
    published = []
    physics = SimpleNamespace(publish=lambda: published.append("pose"))
    original = physics.publish

    def jump(at):
        assert player.physics is None
        if fails:
            raise ValueError("bad room")
        return at

    player = SimpleNamespace(physics=physics, advance=jump)
    if fails:
        with pytest.raises(ValueError, match="bad room"):
            env_render._advance(player, 183)
        assert not published
    else:
        assert env_render._advance(player, 183) == 183
        assert published == ["pose"]
    assert player.physics is physics
    assert physics.publish is original


@pytest.mark.parametrize("hung", [True, False])
def test_private_browser_cleanup(monkeypatch, hung):
    proc = Mock(pid=123)
    proc.wait.side_effect = [subprocess.TimeoutExpired("chrome", 5), 0] if hung else [0]
    proc.poll.side_effect = [None, 0]
    run = Mock()
    monkeypatch.setattr(env_render, "os", SimpleNamespace(name="nt", environ={"SystemRoot": "C:/Windows"}))
    monkeypatch.setattr(subprocess, "run", run)
    env_render._stop_browser(proc)
    if hung:
        assert run.call_args.args[0][1:] == ["/PID", "123", "/T", "/F"]
    else:
        run.assert_not_called()
    proc.kill.assert_not_called()


def test_manual_render_bridge_has_no_live_keepalive():
    from contextlib import closing
    from pai import testing

    with closing(env_render._RenderBridge()) as bridge:
        with env_render.connect(f"ws://127.0.0.1:{bridge.port}", proxy=None,
                                subprotocols=[testing.SUBPROTOCOL], open_timeout=3) as socket:
            assert "serverInfo" in socket.recv(timeout=3)
            assert bridge.fast
            assert bridge.clients[0].ws.ping_interval is None
            assert bridge.clients[0].ws.keepalive_thread is None
