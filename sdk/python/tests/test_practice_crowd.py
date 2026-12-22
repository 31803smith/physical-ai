"""Play only the local club's public practice scene, on a controlled clock."""
from contextlib import closing
from pathlib import Path

import pytest

from pai import environments, sim_scenes, testing


def test_practice_crowd(monkeypatch):
    # Compare different records and speeds with the same opening.
    monkeypatch.setattr("pai.env_deck.randint", lambda low, high: 5)
    folder = Path(__file__).resolve().parents[3] / "environments" / "dj-club"
    if not folder.is_dir():
        pytest.skip("FILAMENT catalog integration")
    scene, moment, facts, _ = environments.practice(folder, "dj-club", 0)
    with closing(testing.lamp_bridge(fast=True)) as bridge:
        testing.FakeBody(bridge)
        testing.FakeRing(bridge)
        testing.seed_catalog(bridge)
        clock = [0.0]
        player = sim_scenes.Player(bridge, lambda _: None, lambda: clock[0])
        player.scene(scene)
        bridge.emit("sim/facts", facts, keep=True)
        events = []
        bridge.on_emit.append(lambda topic, msg: events.append((player.t, msg["level"]))
                              if topic == "crowd/energy" else None)

        def play(titles, speed=1, local=True):
            events.clear()
            player.local_practice = local
            player.play(dict(moment=moment["name"], speed=speed))
            for cue, title in enumerate(titles, 1):
                bridge.emit("music/play", dict(cue=cue, title=title), keep=True)
            clock[0] += 10 / speed
            player.advance(now=clock[0])
            player.play({"pause": True})
            n = len(events)
            clock[0] += 30
            player.advance(now=clock[0])
            assert len(events) == n
            player.play({"pause": False})
            clock[0] += 202 / speed
            player.advance(now=clock[0])
            return list(events)

        silent = play([])
        assert [t for t, _ in silent] == [1.5 + 3 * i for i in range(67)]
        assert silent[-1][1] < 0.01
        assert play([], local=False) == silent[:1]
        steady = ["Lights Up, Doors Open"] * 6
        live = play(steady)
        assert play(steady, speed=4) == live
        assert all(0 <= level <= 1 for _, level in live)
        assert live[8][1] > live[0][1] and live[-1][1] < live[-7][1]
        rough = play([steady[0], "Cotton Sky"])
        assert dict(rough)[37.5] < dict(rough)[34.5]
        requested = play([*steady[:2], "Low Sun", "Long Exhale"])
        assert dict(requested)[61.5] == dict(live)[61.5]
        assert dict(requested)[82.5] > dict(live)[82.5]
        assert dict(requested)[115.5] > dict(live)[115.5]
