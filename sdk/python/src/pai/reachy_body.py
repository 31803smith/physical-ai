"""Switchable local Reachy Mini simulator adapter."""
from importlib.util import find_spec
import sys

KIND = "reachy-mini"
PYTHON_SUPPORT = ("Reachy Mini needs Python 3.11 to 3.13. The lamp works on Python 3.10 to 3.13. "
                  "Python 3.14 supports the lamp without physics.")
INSTALL = PYTHON_SUPPORT + " Install kinematics with python -m pip install 'physical-ai-sdk[reachy]'."
CAPABILITIES = dict(kind=KIND, robot_kind=KIND, say=True, listen=True, look=True, move_head=True,
                    camera=True, microphone=True, speaker=True, antennas=True, body_yaw=True,
                    light=False, ring_light=False)
LAMP = dict(CAPABILITIES, kind="lamp", robot_kind="lamp", antennas=False, light=True, ring_light=True)
CAPS = "body/capabilities"


def model_path(*, fetch=False):
    """Only CLI preparation can request a first-use download."""
    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise ValueError(PYTHON_SUPPORT)
    if find_spec("reachy_mini_rust_kinematics") is None:
        raise ValueError(INSTALL)
    from . import reachy_model
    return reachy_model.model_path(fetch=fetch)


def room(bridge, *, background=True):
    from . import sim_senses
    player = sim_senses.room(bridge, background=background)
    return install(bridge, player) if player else None


def install(bridge, player):
    """Attach to one simulator only, including service calls made by the local runner."""
    from . import sim_files, testing

    if getattr(player, "_reachy_installed", False):
        return player
    bridge.add_topic(CAPS, kind="latest", kept=dict(LAMP))
    refused = bridge.refused_publish

    def guard(client, topic):
        if not client.trusted and topic in ("crowd/laughter", "crowd/mood") and player.file.get("comedy") is True:
            return "Only the audience publishes this topic."
        if not client.trusted and topic == CAPS:
            return "Only the simulator publishes body capabilities."
        return refused(client, topic)

    bridge.refused_publish = guard
    original = player.scene
    active = None

    def scene(request):
        nonlocal active
        with bridge.lock:
            if not request:
                return original(request)
            if request.get("robot_kind") != KIND:
                if active:
                    name = request.get("scene", request.get("name"))
                    if name == 1:
                        sim_files.load(request, player.places)
                    elif not isinstance(name, str) or name not in player.places:
                        raise ValueError("Unknown scene. Run pai env ls to see available environments.")
                    active.detach()
                    active = None
                return original(request)
            try:
                from .reachy_physics import Reachy
            except ImportError as exc:
                raise ValueError("Install mujoco==3.3.7 and reachy-mini-rust-kinematics==1.0.3 for Reachy Mini.") from exc
            file = sim_files.load(request, player.places)
            for moment in file["moments"]:
                moment.pop("example", None)
            if not getattr(bridge, "body", None):
                testing.FakeBody(bridge)
            physics = Reachy(bridge, file.get("physics", {}))
            if player.physics:
                player.physics.complete(all_done=True)
                if not active:
                    bridge.emit("body/limits", player.original_limits, keep=True)
            else:
                bridge.add_topic("world/poses", kind="latest")
                bridge.add_topic("world/contact", kind="event")
            if active:
                # env_prepare reloads this scene before each practice. Keep
                # existing viewer subscriptions and never flash a lamp frame.
                active.attach(physics)
            else:
                active = _Session(player, physics)
            player.file, player.place, player.trusted = file, file["place"], False
            player.keep("sim/scene", file)
            return player.reset()

    for service in bridge.services.values():
        if service["name"] == "sim/scene":
            service["handler"] = scene
    player.scene = scene
    player._reachy_installed = True
    return player


class _Session:
    def __init__(self, player, physics):
        b = player.bridge
        self.player = player
        self.kind = b.metadata.get("robot_kind")
        self.limits = b.kept.get("body/limits")
        self.emit = b.emit
        self.refused = b.refused_publish
        self.rings = []
        from .testing import FakeRing
        for i, handler in enumerate(b.on_publish):
            if isinstance(getattr(handler, "__self__", None), FakeRing):
                handler.__self__.reset_claims()
                self.rings.append(handler)
                b.on_publish[i] = self.no_light
        self.lights = {k: b.kept.get(k) for k in ("light/state", "light/drawn")}
        b.kept.update({k: dict(on=False, level=0) for k in self.lights})
        b.emit = self.filtered
        b.refused_publish = self.guard
        b.metadata["robot_kind"] = KIND
        b.emit(CAPS, dict(CAPABILITIES), keep=True)
        self.refuse_move = b.body._refused
        self.attach(physics)

    def attach(self, physics):
        b = self.player.bridge
        b.emit("body/limits", physics.limits_for(self.limits), keep=True)
        b.body._refused = physics.refused
        b.body.physics = self.player.physics = physics

    def guard(self, client, topic):
        if not client.trusted and topic in ("body/limits", "body/joint_states"):
            return "Only the simulator publishes body state."
        return self.refused(client, topic)

    def filtered(self, topic, payload, *, keep=False):
        if topic not in ("light/drawn", "light/state", "light/reached"):
            self.emit(topic, payload, keep=keep)

    def no_light(self, topic, value):
        # A blocking pai.light waits for arbitration. Resolve as unshown, never as a drawn light.
        if topic == "light/request" and isinstance(value, dict) and isinstance(value.get("claim"), dict):
            self.emit("light/outranked", {"source": value["claim"].get("source"), "by": "no ring light"})

    def detach(self):
        p = self.player
        b = p.bridge
        p.physics.complete(all_done=True)
        b.body.physics = p.physics = None
        b.body._motion = None
        b.body._refused = self.refuse_move
        b.emit, b.refused_publish = self.emit, self.refused
        for handler in self.rings:
            b.on_publish[b.on_publish.index(self.no_light)] = handler
        b.kept.update(self.lights)
        if self.kind is None:
            b.metadata.pop("robot_kind", None)
        else:
            b.metadata["robot_kind"] = self.kind
        b.emit(CAPS, dict(LAMP), keep=True)
        for topic in ("world/poses", "world/contact"):
            b.kept.pop(topic, None)
            b.remove_topic(topic)
        b.emit("body/limits", self.limits, keep=True)
        b.emit("body/joint_states", b.body._joint_state(0), keep=True)
