"""DJ practice runs on the same clock as the public scene."""
from contextlib import closing

from pai import sim_files, sim_scenes, testing


def test_fork_transport():
    moment = dict(name="set", title="Two records", lasts=202, steps=[
        dict(at=1.5, do="event", topic="music/now", message=dict(state="stopped", next_cue=1)),
        dict(at=190, do="event", topic="music/handover", message=dict(ready=True)),
    ])
    scene = dict(sim_files.catalog()["open-office"], name="my-club", music="club", moments=[moment])
    facts = dict(crate=[dict(title=title, bpm=bpm, length_s=30, drops_at_s=[14])
                        for title, bpm in [("First", 100), ("Second", 118)]])
    first, second = facts["crate"][:2]
    with closing(testing.lamp_bridge(fast=True)) as bridge:
        testing.FakeBody(bridge)
        testing.FakeRing(bridge)
        testing.seed_catalog(bridge)
        clock = [0]
        player = sim_scenes.Player(bridge, lambda _: None, lambda: clock[0])
        player.local_practice = True
        player.scene(scene)
        bridge.emit("sim/facts", facts, keep=True)
        events = []
        bridge.on_emit.append(lambda topic, msg: events.append((player.t, msg)) if topic == "music/now" else None)

        def advance(seconds):
            clock[0] += seconds
            return player.advance()

        def cue(number, track, latest=True):
            bridge.emit("music/play", dict(cue=number, title=track["title"]), keep=latest)

        play = dict(moment=moment["name"], speed=4)
        cue(1, first)
        player.play(play)
        advance(0.5)
        assert events[0][0] == 1.5 and events[0][1]["next_cue"] == 1
        cue(1, first)
        cue(1, second)
        cue(1, first, latest=False)
        cue(2, {"title": "Missing"})
        advance(0.75)
        start = events[-1][1]
        assert start["title"] == second["title"] and start["started_s"] == 5
        assert start["position_s"] == 0 and start["bpm"] == second["bpm"]
        assert start["drops_at_s"] == second["drops_at_s"]
        cue(1, first)
        player.play({"pause": True})
        assert advance(100)["elapsed_s"] == 5 and len(events) == 2
        player.play({"pause": False})
        advance(5)
        _, reminder = events[-1]
        assert reminder["title"] == second["title"] and reminder["position_s"] == 20
        assert reminder["ends_in_s"] == 10 and reminder["next_cue"] == 2
        cue(3, first)
        advance(2.5)
        assert events[-1][1]["state"] == "stopped"
        advance(5)
        assert events[-1][1]["next_cue"] == 3
        advance(2.5)
        assert events[-1][1]["title"] == first["title"]
        cue(6, second)
        state = advance(40)
        assert state["elapsed_s"] == 202 and not state["playing"]
        assert events[-1][0] == 185 and events[-1][1]["state"] == "ended"
        assert [msg["next_cue"] for _, msg in events if "next_cue" in msg] == list(range(1, 7))
        player.play(play)
        advance(1.25)
        assert events[-1][1]["state"] == "stopped" and "title" not in events[-1][1]
        player.play({"stop": True})
        assert player.deck is None


def test_follow_music_across_practice_nights(monkeypatch):
    """The same listener gets six tracks at both ends of the practice window."""
    from pai import env_deck

    starts = iter([3, 10])

    def choose(low, high):
        assert (low, high) == (3, 10)
        return next(starts)

    monkeypatch.setattr(env_deck, "randint", choose)
    moment = dict(name="set", title="Night", lasts=202, steps=[
        dict(at=1.5, do="event", topic="music/now", message=dict(state="stopped", next_cue=1)),
    ])
    scene = dict(sim_files.catalog()["open-office"], name="dj-club", music="club", moments=[moment])
    crate = [dict(title=str(i), bpm=120, length_s=30, drops_at_s=[]) for i in range(6)]
    with closing(testing.lamp_bridge(fast=True)) as bridge:
        testing.FakeBody(bridge)
        testing.seed_catalog(bridge)
        clock = [0.]
        player = sim_scenes.Player(bridge, lambda _: None, lambda: clock[0])
        player.local_practice = True
        player.scene(scene)
        bridge.emit("sim/facts", dict(crate=crate), keep=True)
        events = []
        bridge.on_emit.append(lambda topic, msg: events.append((player.t, msg)) if topic == "music/now" else None)

        for first, speed in [(3, 1), (10, 4)]:
            events.clear()
            player.play(dict(moment="set", speed=speed))
            for _ in range(moment["lasts"] * 2):
                clock[0] += .5 / speed
                player.advance()
                if events and events[-1][0] == player.t and (cue := events[-1][1].get("next_cue")):
                    bridge.emit("music/play", dict(cue=cue, title=crate[cue - 1]["title"]), keep=True)
            assert events[0] == (1.5, dict(state="stopped", next_cue=1))
            playing = [(t, m["started_s"], m["position_s"], m["title"]) for t, m in events if m["state"] == "playing"]
            expected = []
            for i, song in enumerate(crate):
                start = first + i * 30
                expected.append((start, start, 0, song["title"]))
                expected.append((start + 20, start, 20, song["title"]))
            assert playing == expected
            assert events[-1][0] == first + 180 and events[-1][1]["state"] == "ended"
