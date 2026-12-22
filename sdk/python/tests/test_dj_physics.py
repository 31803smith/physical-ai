"""Run against the SDK and the FILAMENT example."""
from contextlib import closing

import sys

import pytest

from pai import environments, sim_scenes, testing
from pai.client import move_request


@pytest.fixture
def club(club_folder):
    if sys.version_info >= (3, 14):
        pytest.importorskip("mujoco")
    scene, moment, facts, _ = environments.practice(club_folder, "dj-club", 0)
    with closing(testing.lamp_bridge(fast=True)) as bridge:
        body = testing.FakeBody(bridge)
        # Drive the real interpolation without starting a background clock.
        body.fast = False
        clock = [0.]
        player = sim_scenes.Player(bridge, lambda *_: None, lambda: clock[0])
        player.scene(scene)
        bridge.emit("sim/facts", facts, keep=True)
        yield player, bridge, clock, scene, moment["name"]


def test_reach_motion_contact_and_clock(club):
    import numpy as np

    player, bridge, clock, scene, name = club
    model = player.physics.model
    assert model.nu == 5
    assert model.ngeom == 6 + len(scene["physics"]["solids"]) + len(scene["physics"]["loose"])
    for joint, reach in zip(testing.JOINT_NAMES, testing.PRODUCT_REACH):
        limits = np.array([-reach, reach]) * 2 * np.pi / 4096
        np.testing.assert_allclose(model.joint(joint).range, limits)
        np.testing.assert_allclose(model.actuator(joint).ctrlrange, limits)

    events = []
    bridge.on_emit.append(lambda topic, value: events.append((topic, value)))
    home, reach = [0] * 5, [0, 0, 0, -30, 0]
    request = move_request([home, reach, reach, home, home, home], 350, "bump")
    traces = []
    for speed in (1, 4):
        player.play({"stop": True})
        events.clear()
        bridge.body._begin("bump", request)
        clock[0] += .5
        player.advance()
        assert player.physics.tick == 0
        player.play(dict(moment=name, speed=speed))
        for _ in range(20):
            clock[0] += .1 / speed
            player.advance()
        hits = [v for t, v in events if t == "world/contact"]
        assert [(v["a"], v["b"], v["event"]) for v in hits] == [("lamp", "cup", "hit")]
        states = [v for t, v in events if t == "body/joint_states"]
        assert len(states) == 61 and states[-1]["t"] == 2.
        assert states[5]["position"] != states[5]["commanded"]
        prop = [next(obj for obj in v["objects"] if obj["id"] == "cup")
                for t, v in events if t == "world/poses"]
        assert np.linalg.norm(np.subtract(prop[0]["position"], prop[-1]["position"])) > .002
        assert any(t == "body/gesture" and v["state"] == "over" for t, v in events)
        traces.append((hits, states, prop))
    assert traces[0][0] == traces[1][0]
    # Solver roundoff can differ after a reset at a later absolute clock.
    for stream, keys in [(1, ("position", "velocity", "effort", "commanded")),
                         (2, ("position", "quaternion"))]:
        for key in keys:
            one, four = ([frame[key] for frame in trace[stream]] for trace in traces)
            np.testing.assert_allclose(one, four, atol=1e-5)


def test_pause_reset_fall_and_scene_exit(club):
    player, bridge, clock, scene, name = club
    cup = next(item for item in scene["physics"]["loose"] if item["id"] == "cup")
    cup["position"] = [0., .08, 1.]  # Beyond the booth, over the real floor.
    player.scene(scene)
    events = []
    bridge.on_emit.append(lambda t, v: events.append(v) if t == "world/contact" else None)
    player.play(dict(moment=name, speed=4))
    player.play({"pause": True})
    clock[0] += 1
    player.advance()
    assert player.physics.tick == 0
    player.play({"pause": False})
    clock[0] += .25
    player.advance()
    assert any((e["a"], e["b"], e["event"]) == ("cup", "floor", "fell") for e in events)
    player.play({"stop": True})
    assert bridge.kept["world/poses"]["t"] == 0.
    player.scene({"scene": "home-office-morning"})
    assert bridge.body.physics is None
    assert "world/poses" not in bridge.kept
    assert not any(c["topic"] in ("world/poses", "world/contact") for c in bridge.channels.values())


def test_invalid_world_preserves_active_scene(club):
    player, _, _, scene, _ = club
    previous = player.physics
    scene["physics"]["loose"][0]["shape"] = "mesh"
    with pytest.raises(ValueError, match="physics.json"):
        player.scene(scene)
    assert player.physics is previous


def test_stalled_practice_cannot_skip_a_deck_response(club):
    player, bridge, clock, scene, name = club
    player.local_practice = True
    player.play(dict(moment=name, speed=4))
    notices = []
    bridge.on_emit.append(lambda t, v: notices.append(v) if t == "music/now" else None)
    # At 4x a three second stall would otherwise cross the reminder and the start.
    notice = player.deck.first + 5 * 30 - 10
    clock[0] = (notice - .05) / 4
    player.advance(clock[0])
    assert player.deck.current == 5
    clock[0] += 3
    player.advance()
    assert notice <= player.t < notice + .1
    assert player.deck.current == 5
    assert notices[-1]["next_cue"] == 6
    assert abs(bridge.kept["world/poses"]["t"] - player.t) < 1 / 30
    title = next(iter(player.deck.records))
    player.deck.request(dict(cue=6, title=title))
    clock[0] += .01
    player.advance()
    assert player.t < notice + .2
    clock[0] += 2.5
    player.advance(clock[0])
    assert player.deck.track["title"] == title


def test_final_stage_before_live_reset(club):
    player, bridge, clock, scene, name = club
    player.local_practice = True
    initial = bridge.kept["world/poses"]
    bridge.kept["light/drawn"] = pink = dict(on=True, colour="pink", level=3)
    player.play(dict(moment=name))
    assert bridge.kept["light/drawn"] == pink
    player.duration = 2
    home, reach = [0] * 5, [0, 0, 0, -30, 0]
    bridge.body._begin("bump", move_request([home, reach, reach, home, home, home], 350, "bump"))
    events = []
    bridge.on_emit.append(lambda t, v: events.append((t, v)) if t in ("sim/stage", "world/poses") else None)
    stage = player.advance(2.)
    assert not stage["playing"] and stage["elapsed_s"] == 2
    assert events[-3][1]["t"] == 2
    assert events[-3][1]["objects"] != initial["objects"]
    assert events[-2] == ("sim/stage", stage)
    assert events[-1] == ("world/poses", initial)


def test_resting_world_does_not_drift(club):
    player, bridge, clock, scene, name = club
    player.play(dict(moment=name))
    initial = bridge.kept["world/poses"]["objects"]
    samples = []
    bridge.on_emit.append(lambda t, v: samples.append(v["objects"]) if t == "world/poses" else None)
    player.advance(2.)
    assert len(samples) == 60 and all(frame == initial for frame in samples)


def test_held_light_reuses_one_clock_subscription(monkeypatch):
    import time
    from pai import client

    monkeypatch.setattr(client, "_LIGHT_RENEW", .08)
    with closing(testing.lamp_bridge()) as bridge:
        testing.FakeBody(bridge)
        testing.FakeRing(bridge)
        with client.connect("127.0.0.1", bridge.port) as lamp:
            subscriptions = []
            attach = lamp._attach

            def counted(topics, *args, **kwargs):
                if "expression/state" in topics:
                    subscriptions.append(topics)
                return attach(topics, *args, **kwargs)

            monkeypatch.setattr(lamp, "_attach", counted)
            glow = lamp.light("pink", 3, wait=False)
            try:
                end = time.monotonic() + 5
                while sum(t == "light/request" for t, _ in bridge.published) < 5:
                    assert time.monotonic() < end
                    time.sleep(.01)
                # First read and the one held by the renewer.
                assert len(subscriptions) == 2
            finally:
                glow.release()
                glow._renewing.join(timeout=2)
            assert "expression/state" not in lamp._topics


def test_final_partial_tick_finishes_in_background_loop(club, monkeypatch):
    import threading

    player, bridge, clock, scene, name = club
    player.local_practice = True
    player.play(dict(moment=name, speed=4))
    player.duration = .17

    driver = threading.current_thread()
    real_wait = bridge._closed.wait

    def wake(delay):
        if threading.current_thread() is not driver:
            return real_wait(delay)
        if not player.playing or clock[0] > 1:
            return True
        clock[0] += delay
        return False

    with monkeypatch.context() as patch:
        patch.setattr(bridge._closed, "wait", wake)
        player.run()
    assert not player.playing
    assert bridge.kept["sim/stage"]["elapsed_s"] == .17
    assert bridge.kept["world/poses"]["t"] == 0


@pytest.mark.parametrize("speed", [50, 100])
def test_fast_driver_yields_between_notice_and_first_track(club, monkeypatch, speed):
    import threading

    player, bridge, clock, scene, name = club
    player.local_practice = True
    player.play(dict(moment=name, speed=speed))
    notices = []
    bridge.on_emit.append(lambda t, v: notices.append(v) if t == "music/now" else None)
    driver = threading.current_thread()
    real_wait = bridge._closed.wait

    def wake(delay):
        if threading.current_thread() is not driver:
            return real_wait(delay)
        # The program gets a turn only when the simulator releases its lock.
        if player.deck.current:
            return True
        if notices and not player.deck.queue:
            player.deck.request(dict(cue=1, title=next(iter(player.deck.records))))
        clock[0] += delay
        assert clock[0] < 2
        return False

    with monkeypatch.context() as patch:
        patch.setattr(bridge._closed, "wait", wake)
        player.run()
    assert player.deck.current == 1
    assert player.deck.track is not None


@pytest.mark.parametrize("column,joint,ask,limit", [
    (2, "base_yaw", -56, "22.0° left"),
    (3, "shoulder", -56, "-30.8°"),
])
def test_physical_move_reports_only_the_actuator_limit(club, caplog, column, joint, ask, limit):
    from pai import client

    player, bridge, _, scene, _ = club
    # Reload as env_prepare does after opening the viewer.
    player.scene(scene)
    home = [0] * 5
    frame = home.copy()
    frame[column] = ask
    with client.connect("127.0.0.1", bridge.port) as lamp:
        with pytest.raises(ValueError) as refusal:
            lamp.move([home, frame, home, home], step_ms=800, name="probe", wait=False)
    text = str(refusal.value)
    assert f"frame 1 asks {joint}" in text and limit in text and "wasn't sent" in text
    assert "only as far" not in caplog.text
    assert not bridge.body._motion


def test_post_practice_nod_finishes_without_advancing_the_record(club):
    player, bridge, clock, scene, name = club
    player.local_practice = True
    player.play(dict(moment=name, speed=4))
    player.duration = .5
    finished = player.advance(.125)
    assert not finished["playing"]
    events = []
    bridge.on_emit.append(lambda t, v: events.append(v) if t == "body/gesture" else None)
    for _ in range(2):
        bridge.body._begin("nod", {"gesture": "nod"})
        for _ in range(90):
            state = player.advance(player.last + .05)
            for key in ("run", "elapsed_s", "goals", "playing"):
                assert state[key] == finished[key]
        assert not player.physics.pending
        assert events[-1] == {"name": "nod", "state": "over"}
        idle = player.physics.tick
        player.advance(player.last + 10)
        assert player.physics.tick == idle
    assert [e["state"] for e in events] == ["began", "over"] * 2


def test_robot_use_allows_a_slow_post_practice_nod(club, monkeypatch, tmp_path, capsys):
    import json
    from pai import cli, client
    from pai.errors import Timeout

    player, bridge, clock, scene, name = club
    player.local_practice = True
    player.play(dict(moment=name, speed=4))
    player.duration = .5
    finished = player.advance(.125)
    assert not finished["playing"]

    def slow(self, name, *, timeout):
        # A busy host wakes every 200 ms. The solver admits 100 ms per wake.
        bridge.body._begin(name, {"gesture": name})
        for _ in range(int(timeout / .2)):
            state = player.advance(player.last + .2)
            assert state["elapsed_s"] == finished["elapsed_s"]
            if not player.physics.pending:
                return
        raise Timeout("gesture still pending")

    bridge.metadata["robot_kind"] = "lamp"
    monkeypatch.setenv("PAI_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(client.Lamp, "gesture", slow)
    assert cli.main(["robot", "add", "desk", f"127.0.0.1:{bridge.port}"]) == 0
    capsys.readouterr()
    assert cli.main(["robot", "use", "desk", "--json"]) == 0
    row = json.loads(capsys.readouterr().out)
    assert row["current"] and "warning" not in row
