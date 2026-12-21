from types import SimpleNamespace

import pytest

from pai.env_deck import Deck
from pai.sim_goals import Goal
from pai.sim_scenes import Player


@pytest.mark.parametrize("club,latest,title,cue,current,expected", [
    (True, True, "Song", 1, 0, "met"),
    (True, True, "Unknown", 1, 0, "missed"),
    (True, False, "Song", 1, 0, "missed"),
    (True, True, "Song", 1, 1, "missed"),
    (True, True, "Song", True, 0, "missed"),
    (False, False, "Unknown", 1, 0, "met"),
])
def test_music_goal(club, latest, title, cue, current, expected):
    topic = "music/play"
    data = {"title": title, "cue": cue}
    goal = Goal({"say": "Queue track 1", "topic": topic, "is": {"cue": 1}}, 10)
    bridge = SimpleNamespace(kept={topic: data if latest else data.copy()})
    player = SimpleNamespace(bridge=bridge, t=1, playing=True, paused=False, injecting=False,
                             deck=None, goals=[goal], schedule=lambda *args: None)
    if club:
        player.deck = Deck(player, [dict(title="Song", bpm=100, length_s=30, drops_at_s=[])])
        player.deck.current = current
    Player.observe(player, topic, data)
    assert goal.result(11, bridge.kept)["status"] == expected
    if club:
        assert bool(player.deck.queue) == (expected == "met")
