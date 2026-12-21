"""FILAMENT's Y-up dynamics. Only primitive shapes from the scene enter MJCF."""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np

from .testing import JOINT_NAMES, STANDING, _RADIANS_A_COUNT

HZ = 300
FRAME = HZ // 30
UP = (2**-0.5, -2**-0.5, 0, 0)  # MuJoCo cylinders point along local Z.
REST = STANDING["position"]


def _numbers(values):
    return " ".join(str(float(v)) for v in values)


def _product(a, b):
    out = np.empty(4)
    mj.mju_mulQuat(out, np.asarray(a, float), np.asarray(b, float))
    return out


def _pose(item):
    p = item["position"]
    x, y, z, w = item.get("quaternion", [0, 0, 0, 1])
    if len(p) != 3 or not all(type(v) in (float, int) and abs(v) <= 50 for v in (*p, x, y, z, w)):
        raise ValueError("Invalid position")
    if abs(math.hypot(x, y, z, w) - 1) > .001:
        raise ValueError("Expected a unit quaternion")
    return dict(pos=_numbers(p), quat=_numbers((w, x, y, z)))


def _prop(world, item, free):
    x, y, z = item["size"]
    if not all(type(v) in (float, int) and .002 <= v <= 40 for v in (x, y, z)):
        raise ValueError("Invalid dimensions")
    tag = item["id"]
    parent = ET.SubElement(world, "body", name=tag, **_pose(item))
    geom = dict(name=tag, type=item["shape"])
    if free:
        mass = item["mass"]
        if type(mass) not in (float, int) or not .005 <= mass <= 5:
            raise ValueError("Invalid mass")
        ET.SubElement(parent, "freejoint")
        geom.update(mass=str(mass))
    if item["shape"] == "box":
        geom.update(size=_numbers((x/2, y/2, z/2)))
    elif item["shape"] == "cylinder" and x == z:
        geom.update(size=_numbers((x/2, y/2)), quat=_numbers(UP))
    else:
        raise ValueError("Expected box or cylinder")
    ET.SubElement(parent, "geom", **geom)


# lamp.glb, child pivots and rest rotations (wxyz), in chain order. The viewer turns
# wrist_pitch up 20 degrees, then pitch increases with encoder counts toward down.
# Masses from Lamp School body.ts CHAIN. Servo gains are approximations in SI units.
LINKS = (
    ("base_yaw", (0, .043, 0), (.707094, .000281, .707119, .000306), "0 -1 0", .12, 12, .50),
    ("shoulder", (0, .047079, 0), (.927326, -.374254, -.000252, -.000390), "1 0 0", .10, 36, 1.50),
    ("elbow", (0, .137001, 0), (.708066, .706143, -.000390, .002007), "-1 0 0", .14, 24, .85),
    ("head_pitch", (0, .098250, 0), (.999972, -.004929, .000573, -.005682), "1 0 0", .05, 9, .32),
    ("head_roll", (.000008, .056025, -.002936), (.700706, .713437, .001767, .003955), "0 0 1", .18, 6, .16),
)


def _lamp(root, world, mount, reaches):
    base = ET.SubElement(world, "body", name="lamp", **_pose(mount))
    collision = dict(contype="2", conaffinity="1")
    ET.SubElement(base, "geom", type="cylinder", size=".09 .0265", pos="0 .0265 0",
                  quat=_numbers(UP), mass=".9", **collision)
    parent = ET.SubElement(base, "body", axisangle="0 1 0 -.36")
    drive = ET.SubElement(root, "actuator")
    for i, (name, pos, quat, axis, mass, kp, kv) in enumerate(LINKS):
        # The viewer subtracts its encoder stand from the SDK's resting
        # readings before applying bone rotations (LiveLamp.limits, poseOf).
        stand = dict(base_yaw=2015, shoulder=2641, elbow=2579, head_pitch=1900, head_roll=2044)
        angle = REST[JOINT_NAMES.index(name)] - (stand[name] - 2048) * _RADIANS_A_COUNT
        if name == "head_pitch":
            angle -= math.radians(20)
        turn = np.empty(4)
        mj.mju_axisAngle2Quat(turn, np.fromstring(axis, sep=" "), angle)
        quat = _product(quat, turn)
        parent = ET.SubElement(parent, "body", name=name, pos=_numbers(pos), quat=_numbers(quat),
                               gravcomp="1")
        low, high = reaches[name]
        limits = _numbers((-low * _RADIANS_A_COUNT, high * _RADIANS_A_COUNT))
        ET.SubElement(parent, "joint", name=name, axis=axis, range=limits, armature=".0007",
                      solreflimit=".008 1")
        if name == "head_roll":
            ET.SubElement(parent, "geom", type="cylinder", pos="0 .061 0",
                          size=".077 .063", quat=_numbers(UP), mass=str(mass), **collision)
        else:
            ET.SubElement(parent, "geom", type="capsule", size=(".034", ".023", ".019", ".017")[i],
                          fromto="0 0 0 " + _numbers(LINKS[i+1][1]), mass=str(mass), **collision)
        ET.SubElement(drive, "position", name=name, joint=name, kp=str(kp), kv=str(kv),
                      ctrlrange=limits, forcerange="-3 3")


def _model(spec, reaches):
    if not isinstance(spec, dict) or not all(isinstance(spec.get(key), list) for key in ("solids", "loose")):
        raise ValueError("physics.json needs solids and loose arrays.")
    fixed, loose = len(spec["solids"]), len(spec["loose"])
    if not 1 <= fixed <= 128 or loose > 12:
        raise ValueError(f"physics.json has {fixed} fixed and {loose} loose bodies. Use 1–128 fixed and 0–12 loose. "
                         "Include a floor or counter. Group decorative meshes with kit.decor(group) or "
                         'set collision: "none" on visual kit pieces.')
    root = ET.Element("mujoco")
    ET.SubElement(root, "compiler", angle="radian", autolimits="true")
    option = ET.SubElement(root, "option", gravity="0 -9.81 0", timestep=str(1/HZ), integrator="implicitfast")
    # Multiple contact points keep upright cylinders from spinning at rest.
    ET.SubElement(option, "flag", multiccd="enable")
    ET.SubElement(ET.SubElement(root, "default"), "geom", solref=".01 1", friction=".65 .003 .0003",
                  conaffinity="3")
    world = ET.SubElement(root, "worldbody")
    _lamp(root, world, spec["lamp"], reaches)
    used = {"lamp", "world", *JOINT_NAMES}
    for group in ("solids", "loose"):
        for item in spec[group]:
            tag = item["id"]
            if not re.fullmatch("[a-z][a-z0-9_-]{0,63}", tag) or tag in used:
                raise ValueError("Invalid or duplicate object id")
            used.add(tag)
            _prop(world, item, group == "loose")
    return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))


class Club:
    def __init__(self, bridge, spec):
        from .testing import MOVE_JOINTS

        self.bridge = bridge
        self.body = bridge.body
        try:
            self.reaches = dict(zip(MOVE_JOINTS, self.body._reach()))
            self.model = _model(spec, self.reaches)
        except (AttributeError, KeyError, TypeError, OverflowError, ValueError) as error:
            raise ValueError(f"Invalid physics.json. Check the solids, loose objects and lamp. {error}") from error
        self.data = mj.MjData(self.model)
        self.props = [(item["id"], self.data.body(item["id"]).xpos, self.data.body(item["id"]).xquat)
                      for item in spec["loose"]]
        self.names = [self.model.geom(i).name or "lamp" for i in range(self.model.ngeom)]
        self.dynamic = {"lamp", *(name for name, *_ in self.props)}
        self.order = [self.model.joint(n).id for n in JOINT_NAMES]
        self.limits = self.model.actuator_ctrlrange
        self.tick = 0
        self.pending = []
        self.epoch = 0.

    def limits_for(self, limits):
        # The sample lamp's two-count roll window is not this arm's travel.
        # Use the same per-servo reach as move admission and the actuators.
        joints = []
        for joint in limits["joints"]:
            low, high = self.reaches[joint["name"]]
            zero = joint.get("stand", joint.get("home"))
            joints.append(dict(joint, min=zero - low, max=zero + high, reach=dict(low=low, high=high)))
        return dict(limits, joints=joints)

    def _supported(self):
        """Initially upright props resting fully on the flat booth can sleep.

        At exact tangency a contact solver can alternate free fall and support
        by fractions of a millimetre. Sleep only at the exported rest pose.
        A collision wakes the prop permanently for this run.
        """
        sleeping = {}
        if "booth" not in self.names:
            return sleeping
        top = self.data.geom("booth")
        size = self.model.geom("booth").size
        if not np.allclose(top.xmat.reshape(3, 3)[:, 1], [0, 1, 0]):
            return sleeping
        for name, pos, quat in self.props:
            geom = self.model.geom(name)
            radius = geom.size[0] if geom.type[0] == mj.mjtGeom.mjGEOM_CYLINDER else math.hypot(geom.size[0], geom.size[2])
            x, y, z = top.xmat.reshape(3, 3).T @ (pos - top.xpos)
            if (abs(y - size[1] - geom.size[1]) < 1e-8 and abs(x) + radius <= size[0]
                    and abs(z) + radius <= size[2] and abs(quat[1]) + abs(quat[3]) < 1e-8):
                body = self.model.body(name)
                q, v = int(body.jntadr[0]), int(body.dofadr[0])
                start = int(self.model.jnt_qposadr[q])
                sleeping[name] = (slice(start, start + 7), slice(v, v + 6))
        return sleeping

    @property
    def next_sample(self):
        return (self.tick // FRAME + 1) * FRAME / HZ

    @property
    def time(self):
        return self.epoch + self.tick / HZ

    def reset(self, starting=False):
        mj.mj_resetData(self.model, self.data)
        mj.mj_forward(self.model, self.data)
        self.sleeping = self._supported()
        self.epoch = self.time if starting else 0.
        self.tick = 0
        self.last_contact = {}
        self.touching = set()
        # Programs connect before sim/play. A move already in progress must
        # survive the change of clock origin and still report its completion.
        if not starting:
            self.pending.clear()
            self.body._motion = None
            self.body._mood_now = ("resting", 0.)
            self.body._face = (0., 0., 0.)
        self.body._eased = [0.] * 5
        self.publish()

    def begin(self, name, request):
        duration = self.body._takes(name, request)
        self.pending.append((self.time + duration + self.body.after, name, self.body._motion))

    def complete(self, all_done=False):
        # Resolve moves on the same step at 1x and 4x, even during catch-up.
        for item in self.pending.copy():
            deadline, name, motion = item
            if all_done or self.time >= deadline:
                self.pending.remove(item)
                if self.body._motion is motion:
                    self.body._motion = None
                self.bridge.emit("body/gesture", {"name": name, "state": "over"})
                self.body.told.set()

    def advance(self, target):
        d = self.data
        while self.tick < int(target * HZ + 1e-7):
            # Sample the same interpolation as the non-physical lamp. Ease idle
            # poses at the body's normal cadence, independently of the solver.
            if self.tick % 24 == 0 or self.body._motion is not None:
                position, _ = self.body._posture(self.time)
                for i, j in enumerate(self.order):
                    low, high = self.limits[j]
                    d.ctrl[j] = max(low, min(high, position[i] - REST[i]))
            mj.mj_step(self.model, d)
            self.tick += 1
            if self.pending:
                self.complete()
            self.contacts()
            for pose, speed in self.sleeping.values():
                d.qpos[pose] = self.model.qpos0[pose]
                d.qvel[speed] = 0
                d.qacc_warmstart[speed] = 0
            if not self.tick % FRAME:
                mj.mj_kinematics(self.model, d)
                self.publish()

    def contacts(self):
        now = set()
        for i, j in self.data.contact.geom:
            a, b = self.names[i], self.names[j]
            if b == "lamp" or a not in self.dynamic:
                a, b = b, a
            if b != "booth":
                self.sleeping.pop(a, None)
                self.sleeping.pop(b, None)
            # Never announce a cup merely resting on the tabletop.
            if a != "lamp" and b not in self.dynamic and b != "floor":
                continue
            pair = (a, b)
            if pair not in self.touching and pair not in now and self.time - self.last_contact.get(pair, -1) > .25:
                self.last_contact[pair] = self.time
                self.bridge.emit("world/contact", dict(t=self.tick / HZ, a=a, b=b,
                                                      event="fell" if b == "floor" else "hit"))
            now.add(pair)
        self.touching = now

    def publish(self):
        d = self.data
        objects = [dict(id=name, position=p.tolist(), quaternion=[*q[1:].tolist(), float(q[0])])
                   for name, p, q in self.props]
        self.bridge.emit("world/poses", dict(t=self.tick / HZ, objects=objects), keep=True)
        self.bridge.emit("body/joint_states", dict(
            t=self.tick / HZ, name=list(JOINT_NAMES), position=(d.qpos[self.order] + REST).tolist(),
            velocity=d.qvel[self.order].tolist(), effort=d.actuator_force[self.order].tolist(),
            commanded=(d.ctrl[self.order] + REST).tolist()), keep=True)
