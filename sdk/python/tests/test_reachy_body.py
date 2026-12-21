"""Local simulator tests using the optional Reachy Mini model."""
from contextlib import closing, contextmanager
from pathlib import Path
from types import SimpleNamespace
import math
import os

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("mujoco")
pytest.importorskip("reachy_mini_rust_kinematics")
model = pytest.importorskip("pai.reachy_model")
try:
    model.model_path()  # Offline only. Never fetch model assets for a test.
except ValueError:
    pytest.skip("requires an installed or cached Reachy Mini model", allow_module_level=True)

import pai
from pai import environments, reachy_body as plugin, sim_scenes, sim_services, testing
from pai.reachy_physics import CLIPS, MOTORS
from pai.client import move_request

ROOT = Path(os.getenv("PAI_ENVIRONMENTS", Path(__file__).resolve().parents[3] / "environments"))


def scene(name="dj-club"):
    return environments.practice(ROOT / name, name, 0)


@contextmanager
def manual():
    with closing(testing.lamp_bridge(fast=True)) as b:
        testing.FakeBody(b).fast = False
        testing.FakeRing(b)
        p = plugin.install(b, sim_scenes.Player(b, lambda *_: None, lambda: 0.))
        p.local_practice = True
        yield b, p


def test_lamp_does_not_load_model(monkeypatch):
    monkeypatch.setattr(plugin, "model_path", lambda: pytest.fail("unexpected model lookup"))
    with manual() as (b, p):
        p.scene(scene()[0])
        assert b.kept[plugin.CAPS]["light"]


def test_installed_linkage_and_limits():
    with manual() as (b, p):
        s, *_ = scene()
        p.scene(dict(s, robot_kind=plugin.KIND))
        ph = p.physics
        assert ph.model.neq == 5
        assert [ph.model.actuator(i).name for i in range(ph.model.nu)] == list(MOTORS)
        assert ph.model.cam("eye_camera").fovy[0] == 80
        assert ph.model.opt.timestep == .002
        assert np.allclose(np.degrees(ph.limits[0]), [-160, 160])
        assert b.kept["body/limits"]["units"] == "rad"
        assert b.body._refused(dict(frames=[[0, 0, 1950, 0, 0]], step_ms=500))
        assert not b.body._refused(dict(frames=[[0, 0, 1600, 0, 0]], step_ms=500))
        # Pitch and roll are in the turning body's frame even at 90 degrees.
        a = ph.solve(np.radians([10, 5, 0, 15, -20]))
        c = ph.solve(np.radians([10, 5, 90, 15, -20]))
        np.testing.assert_allclose(c[1:], a[1:], atol=1e-8)
        np.testing.assert_allclose(np.degrees(c[-2:]), [-15, 20])
        for peak, _ in CLIPS.values():
            for scale in (-1., -.5, 0., .5, 1.):
                assert np.isfinite(ph.solve(scale * np.radians(peak))).all()


@pytest.mark.parametrize("name", ["dj-club"])
def test_room_clock_camera_and_mount(name):
    with manual() as (b, p):
        s, m, facts, _ = scene(name)
        s["physics"][plugin.KIND] = dict(s["physics"]["lamp"], quaternion=[0, math.sin(.3), 0, math.cos(.3)])
        p.scene(dict(s, robot_kind=plugin.KIND))
        b.emit("sim/facts", facts, keep=True)
        samples = []
        b.on_emit.append(lambda k, v: samples.append(v) if k == "body/joint_states" else None)
        req = move_request([[0]*5, [10, 5, 20, 35, -25], [0]*5], 800, "tilt")
        traces = []
        for speed in (1, 4):
            p.play({"stop": True})
            samples.clear()
            p.play(dict(moment=m["name"], speed=speed))
            b.body._begin("tilt", req)
            for step in range(1, 41):
                p.advance(step / (10 * speed))
            assert len(samples) == 121
            first, mid = samples[0], samples[24]
            assert first["mount"] == s["physics"][plugin.KIND]
            assert len(first["poses"]) == 17
            assert first["poses"][0]["id"] == "body_foot_3dprint"
            np.testing.assert_allclose(first["poses"][0]["position"], 0, atol=1e-9)
            np.testing.assert_allclose(abs(first["poses"][0]["quaternion"][-1]), 1, atol=1e-9)
            assert np.linalg.norm(np.subtract(mid["camera"]["position"], first["camera"]["position"])) > .003
            assert abs(mid["position"][0]) > .1 and np.min(np.abs(mid["position"][-2:])) > .1
            assert not np.any(p.physics.data.warning.number)
            traces.append(samples.copy())
        assert traces[0] == traces[1]


def test_real_client_speech_gaze_gesture_and_no_ring():
    with closing(testing.lamp_bridge(trust="local-test")) as b:
        testing.FakeBody(b)
        testing.FakeRing(b)
        testing.seed_catalog(b)
        sim_services.SimServices(b)
        p = plugin.room(b)
        p.local_practice = True
        s, m, facts, _ = scene()
        p.scene(dict(s, robot_kind=plugin.KIND))
        b.emit("sim/facts", facts, keep=True)
        with pai.connect("127.0.0.1", port=b.port), pai.listen("voice/heard") as voices:
            p.play(dict(moment=m["name"], speed=4))
            assert not pai.latest(plugin.CAPS)["light"]
            with pai.light("pink", 3) as glow:
                assert glow.shown is False
                assert not pai.latest("light/drawn")["on"]
            assert next(iter(voices))["text"]
            assert pai.say("Hello there!")["outcome"] == "spoken"
            pai.call("body/mood", dict(mood="listening", level=1))
            pai.call("body/gaze", dict(face=dict(x=.9, y=.5, size=1, turned=0)))
            assert p.physics.target()[0] != 0
            assert pai.gesture("antenna_perk")["state"] == "over"
            assert pai.move([[0]*5, [5, 3, 10, 15, -20], [0]*5], step_ms=800, name="tilt")["state"] == "over"
            p.play({"stop": True})
            p.scene(s)
            assert pai.latest(plugin.CAPS)["light"]
            assert pai.latest("body/joint_states")["name"] == list(testing.JOINT_NAMES)
            with pai.light("pink", 3) as glow:
                assert glow.shown


def test_repeat_prepare_preserves_subscriptions_and_active_body():
    with manual() as (b, p):
        s = dict(scene()[0], robot_kind=plugin.KIND)
        p.scene(s)
        ids = {k for k, v in b.channels.items() if v["topic"] in ("world/poses", plugin.CAPS)}
        assert len(ids) == 2
        messages = []
        b.on_emit.append(lambda k, v: messages.append(v["name"]) if k == "body/joint_states" else None)
        p.scene(s)
        assert ids <= set(b.channels)
        assert messages == [list(MOTORS)]
        with pytest.raises(ValueError):
            p.scene({"scene": "unknown"})
        assert p.physics and b.kept[plugin.CAPS]["kind"] == plugin.KIND
        assert b.refused_publish(SimpleNamespace(trusted=False), plugin.CAPS)
        p.scene({"scene": "home-office-morning"})
        assert b.kept[plugin.CAPS]["kind"] == "lamp"
        assert b.body.physics is None
