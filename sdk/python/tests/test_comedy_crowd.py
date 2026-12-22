"""Local comedy audience and timing tests."""
from contextlib import closing, contextmanager
from pathlib import Path
from types import SimpleNamespace


from pai import environments, sim_scenes, testing
from pai.comedy_crowd import Crowd, LAUGHTER, MOOD, Player, SOUND, TOPICS

FACTS = dict(seed=731, topic="lost keys", heckler="rex", party="bea")
LINE = "I lost my keys. But my door is taking it personally."


@contextmanager
def room(local=True, cls=Player):
    with closing(testing.lamp_bridge(fast=True)) as b:
        clock = [0.]
        p = cls(b, lambda *_: None, lambda: clock[0])
        p.local_practice = local
        yield p, b, clock


def comedy(p, b):
    guest = dict(p.place["people"][0], id="rex", at="chair")
    step = dict(at=10, do="say", who="rex", text="What about a locksmith?", takes=2)
    m = dict(name="set", title="Night", lasts=300, steps=[step])
    p.scene(dict(p.file, comedy=True, place=dict(p.place, people=[guest], rest=[]), moments=[m]))
    b.emit("sim/facts", FACTS, keep=True)
    events = []
    b.on_emit.append(lambda k, v: events.append((k, v)) if k in TOPICS else None)
    return events


def test_full_set_repeat_speed_protection_and_exit():
    with room() as (p, b, clock):
        events = comedy(p, b)
        expected = None
        for speed in (1, 4, 1):
            events.clear()
            origin = clock[0]
            p.play(dict(moment="set", speed=speed))
            assert set(TOPICS.items()) <= {(c["topic"], c.get("lamp_kind")) for c in b.channels.values()}
            assert b.kept[MOOD]["t"] == 0
            for k in (LAUGHTER, MOOD, "body/gesture", "world/contact"):
                assert b.refused_publish(SimpleNamespace(trusted=False), k)
            assert not b.refused_publish(SimpleNamespace(trusted=False), SOUND)
            for t in range(1, 301):
                clock[0] = origin + t / speed
                p.advance(clock[0])
                if t == 2:
                    b.emit("voice/said", dict(text=LINE))
                if t == 13:
                    assert p.crowd.interruption[:2] == (12, "rex")
                    b.emit("voice/said", dict(text="Rex, the locksmith is my emergency contact!"))
                if t == 270:
                    b.emit("voice/said", dict(text=LINE))
            assert [v["kind"] for k, v in events if k == LAUGHTER] == ["laugh", "laugh", "groan"]
            assert {v["t"] for k, v in events if k == MOOD} >= set(range(301))
            assert not p.playing
            if expected is not None:
                assert events == expected
            expected = events.copy()
        p.scene({"scene": "home-office-morning"})
        assert MOOD not in b.kept
        assert not set(TOPICS).intersection(c["topic"] for c in b.channels.values())


def first(seed=731, text=LINE, extras=(), heard=None):
    a = Crowd(dict(FACTS, seed=seed))
    if heard:
        a.hear(0, "rex", heard)
    if text:
        a.observe(1, "voice/said", {"text": text})
    for k, v in extras:
        a.observe(2, k, v)
    return a.tick(8), a.mood(8)


def test_practice_seed():
    assert first() == first()
    assert first()[0]["guests"] != first(seed=928)[0]["guests"]


def test_pauses_and_callbacks():
    a = Crowd(FACTS)
    a.observe(0, "voice/said", dict(text=LINE))
    end = testing.SAY_SECONDS + testing.SAY_SECONDS_A_CHARACTER * len(LINE)
    assert a.tick(end + .5) is None
    assert a.tick(end + 1)["kind"] == "laugh"
    a.observe(25, "voice/said", dict(text="My door hired an attorney."))
    assert a.tick(30)["kind"] == "laugh"
    assert first(text="My door hired an attorney.")[0] is None
    rushed = Crowd(FACTS)
    rushed.observe(0, "voice/said", dict(text=LINE))
    rushed.observe(end, "voice/said", dict(text="My door hired an attorney."))
    assert rushed.tick(end + 1) is None
    result = rushed.tick(end + 4)
    assert not result or result["kind"] == "groan"


def test_reply_and_visual_bits():
    assert first(heard="Who lost their keys?")[1]["heckler"] > first(heard="What time is it?")[1]["heckler"]
    hit = ("world/contact", dict(a="lamp", b="glass", event="hit"))
    move = ("body/gesture", dict(name="nod", state="began"))
    light = ("light/drawn", dict(on=True, colour="red", level=3))
    sound = (SOUND, dict(kind="rimshot"))
    for extra in (hit, move, light, sound):
        assert first(extras=[extra])[0]["level"] > first()[0]["level"]
    assert first(text="", extras=[light, sound])[0] is None
    assert first(text="", extras=[move, light])[0]["kind"] == "laugh"
    assert first(text="", extras=[hit])[0]["kind"] == "laugh"
    assert first(text="", extras=[("world/contact", dict(a="glass", b="floor", event="fell"))])[0] is None
    assert first(extras=[light] * 50) == first(extras=[light])


def test_filament_same_deck_and_no_comedy_topics(monkeypatch):
    # Compare the two players on the same practice night.
    monkeypatch.setattr("pai.env_deck.randint", lambda low, high: 7)
    folder = Path(__file__).resolve().parents[3] / "environments" / "dj-club"
    scene, m, facts, _ = environments.practice(folder, "dj-club", 0)

    def run(cls):
        with room(cls=cls) as (p, b, clock):
            testing.FakeBody(b)
            p.scene(scene)
            b.emit("sim/facts", facts, keep=True)
            out = []
            b.on_emit.append(lambda k, v: out.append((k, v)) if k.startswith(("crowd/", "music/")) else None)
            p.play(dict(moment=m["name"], speed=4))
            for tick in range(1, 2021):
                clock[0] = tick / 40
                if tick % 300 == 1 and tick < 1800:
                    cue = tick // 300 + 1
                    b.emit("music/play", dict(cue=cue, title=facts["crate"][cue-1]["title"]), keep=True)
                p.advance(clock[0])
            assert not set(TOPICS).intersection(c["topic"] for c in b.channels.values())
            assert sum(k == "music/now" and v.get("position_s") == 0 for k, v in out) == 6
            return out

    assert run(Player) == run(sim_scenes.Player)


def test_room_clock_pause_after_say_returns_and_scene_restores_handler():
    with room() as (p, b, clock):
        service = next(s for s in b.services.values() if s["name"] == "voice/say")

        def say(request):
            b.emit("voice/said", dict(text=request["text"], finished=True))
            p.advance(2)  # The room advanced only two seconds during a four-second line.
            return {"outcome": "spoken"}

        service["handler"] = say
        events = comedy(p, b)
        p.play(dict(moment="set"))
        service["handler"]({"text": LINE})
        p.advance(2.5)
        assert not any(k == LAUGHTER for k, v in events)
        p.advance(3)
        assert [v["t"] for k, v in events if k == LAUGHTER] == [2.75]
        p.scene({"scene": "home-office-morning"})
        assert service["handler"] is say


def test_seats_and_repeated_material():
    people = [dict(id="bea", at="seat-11"), dict(id="rex", at="seat-7")]
    a = Crowd(FACTS, people)
    assert a.heckler_seat == 7 and a.table == 11
    a.hear(5, "rex", "How many pockets do you have?")
    before = a.mood(5)["heckler"]
    line = {"text": "Pockets? I am a coat rack who got promoted."}
    a.observe(6, "voice/said", line)
    assert a.tick(12)["kind"] == "laugh"
    assert a.mood(12)["heckler"] > before
    a.observe(15, "voice/said", line)
    assert a.tick(21)["kind"] == "groan"


def test_silent_prop_bits_in_the_actual_club():
    from pai.client import move_request

    folder = Path(__file__).resolve().parents[3] / "environments" / "comedy-club"
    scene, moment, facts, _ = environments.practice(folder, "comedy-club", 0)
    scene["comedy"] = True  # also exercise the model without the metadata adapter
    with room() as (p, b, clock):
        testing.FakeBody(b).fast = False
        p.scene(scene)
        b.emit("sim/facts", facts, keep=True)
        events = []
        b.on_emit.append(lambda k, v: events.append((k, v)) if k in (LAUGHTER, "world/contact") else None)
        for yaw, shoulder, prop in ((0, 30, None), (0, -30, "stool"), (-20, -30, "glass"), (-20, 30, "mic-stand")):
            p.play({"moment": moment["name"]})
            events.clear()
            home = [0] * 5
            reach = [0, 0, yaw, shoulder, 0]
            b.body._begin("bump", move_request([home, reach, reach, home, home, home], 350, "bump"))
            for i in range(1, 31):
                p.advance(i / 10)
            if prop is None:
                assert events == []
            else:
                assert events[0][0] == "world/contact"
                assert (events[0][1]["a"], events[0][1]["b"]) == ("lamp", prop)
                assert [v["kind"] for k, v in events if k == LAUGHTER] == ["laugh"]
