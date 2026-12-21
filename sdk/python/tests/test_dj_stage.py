from unittest.mock import Mock, call

import pytest

from pai import env_cli
from pai.errors import LampError, Timeout, UnknownTopic


@pytest.mark.parametrize("first", [None, {}, {"scene": "dj-club"}, Timeout("late"), UnknownTopic("sim/stage")])
def test_slow_stage(first):
    sim = Mock()
    active = {"scene": "dj-club", "playing": True}
    sim.latest.side_effect = [first, active]
    assert env_cli._stage(sim, "dj-club") is active
    assert sim.latest.call_args_list == [call("sim/stage", timeout=2), call("sim/stage", timeout=8)]
    sim.call.assert_not_called()


def test_missing_stage_is_actionable():
    sim = Mock()
    sim.latest.return_value = None
    with pytest.raises(LampError, match="sim/stage.*10 seconds.*pai robot stop.*pai env open dj-club"):
        env_cli._stage(sim, "dj-club")
    assert sim.latest.call_count == 2
    sim.call.assert_not_called()


def test_ready_or_disconnected_never_retried():
    sim = Mock()
    ready = {"scene": "dj-club", "playing": False}
    sim.latest.side_effect = [ready, LampError("connection lost")]
    assert env_cli._stage(sim, "dj-club") is ready
    with pytest.raises(LampError, match="connection lost"):
        env_cli._stage(sim, "dj-club")
    assert sim.latest.call_count == 2
