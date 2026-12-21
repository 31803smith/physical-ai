"""Reachy Mini v1.16.0, using its own MJCF, closed linkage and inverse kinematics."""
import json
import math
import re
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np
from reachy_mini_rust_kinematics import ReachyMiniRustKinematics

from .dj_physics import Club, _pose, _prop, _numbers, _product
from .reachy_body import KIND, model_path
from .testing import _RADIANS_A_COUNT

HZ = 500
MOTORS = ("yaw_body", *(f"stewart_{i}" for i in range(1, 7)), "right_antenna", "left_antenna")
# Columns are the robot's forward, left and up in Three coordinates.
AXES = np.array([[0., -1., 0.], [0., 0., 1.], [-1., 0., 0.]])
# Animation choices in degrees, not dimensions or hardware limits.
# (pitch, roll, yaw, right antenna, left antenna), oscillations
CLIPS = {
    "nod": ((12, 0, 0, 10, -10), 2),
    "headshake": ((0, 0, 18, 12, 12), 2),
    "greeting": ((5, -9, 15, 35, -25), 1),
    "laugh": ((8, 4, 0, 24, -24), 4),
    "shy": ((10, -7, -9, -35, 35), .5),
    "stretching": ((-10, 5, 12, 30, -30), 1),
    "antenna_wave": ((0, 0, 0, 42, 42), 2),
    "antenna_perk": ((-5, 0, 0, 36, -36), .5),
}


def _quat(matrix):
    q = np.empty(4)
    mj.mju_mat2Quat(q, np.ascontiguousarray(matrix).reshape(9))
    return q


def _xyzw(q):
    return [*q[1:].tolist(), float(q[0])]


def _model(xml, spec, mount):
    root = ET.parse(xml).getroot()
    root.find("compiler").set("meshdir", str(xml.parent / "assets"))
    option = ET.SubElement(root, "option", gravity="0 -9.81 0", timestep=str(1 / HZ))
    ET.SubElement(option, "flag", multiccd="enable")
    world = root.find("worldbody")
    base = world.find("body")
    base.set("pos", _pose(mount)["pos"])
    q = _product(np.fromstring(_pose(mount)["quat"], sep=" "), _quat(AXES))
    base.set("quat", _numbers(q))
    # The release includes collision meshes. Keep their shapes, disabling
    # self collisions only. The booth and its objects use a different bit.
    for geom in base.iter("geom"):
        if geom.get("class") == "collision":
            geom.set("contype", "2")
            geom.set("conaffinity", "1")
    used = {b.get("name") for b in base.iter("body")} | {"world", KIND}
    for group, limit in (("solids", 128), ("loose", 12)):
        objects = spec.get(group, [])
        if not isinstance(objects, list) or len(objects) > limit:
            raise ValueError(f"Expected at most {limit} {group} bodies.")
        for item in objects:
            key = item["id"]
            if not re.fullmatch("[a-z][a-z0-9_-]{0,63}", key) or key in used:
                raise ValueError("Invalid or duplicate object id")
            used.add(key)
            _prop(world, item, group == "loose")
            world[-1].find("geom").set("conaffinity", "3")
    return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode")), q


class Reachy(Club):
    def __init__(self, bridge, spec):
        self.bridge, self.body = bridge, bridge.body
        xml = model_path()
        config = json.loads((xml.parents[3] / "assets/kinematics_data.json").read_bytes())
        self.ik = ReachyMiniRustKinematics(config["motor_arm_length"], config["rod_length"])
        self.height = config["head_z_offset"]
        for motor in config["motors"]:
            self.ik.add_branch(motor["branch_position"], np.linalg.inv(motor["T_motor_world"]),
                               1 if motor["solution"] else -1)
        try:
            mount = spec.get(KIND, spec.get("lamp", {"position": [0, 0, 0]}))
            self.mount = dict(position=mount["position"], quaternion=mount.get("quaternion", [0, 0, 0, 1]))
            m, orientation = _model(xml, spec, self.mount)
        except (AttributeError, KeyError, TypeError, IndexError, ValueError) as exc:
            raise ValueError(f"Invalid Reachy Mini room or mount: {exc}") from exc
        self.model = m
        self.inverse = orientation * np.array([1, -1, -1, -1])
        self.rotation = np.empty(9)
        mj.mju_quat2Mat(self.rotation, orientation)
        self.rotation = self.rotation.reshape(3, 3).T
        self.origin = np.array(self.mount["position"])
        self.q = [int(m.joint(n).qposadr[0]) for n in MOTORS]
        self.v = [int(m.joint(n).dofadr[0]) for n in MOTORS]
        self.limits = m.actuator_ctrlrange.copy()
        # Antenna joints are continuous in MJCF. Respect hardware_config.yaml's
        # one-turn 0..4095 position control, opposite sign in MuJoCo.
        self.limits[-2:] = np.array([-2047, 2048]) * _RADIANS_A_COUNT
        d = self.data = mj.MjData(m)
        self.props = [(i["id"], d.body(i["id"]).xpos, d.body(i["id"]).xquat) for i in spec.get("loose", [])]
        prop_ids = {i["id"] for k in ("solids", "loose") for i in spec.get(k, [])}
        self.bodies = [(m.body(i).name, i) for i in range(1, m.nbody)
                       if m.body(i).name and m.body(i).name not in prop_ids]
        self.names = [m.geom(i).name or KIND for i in range(m.ngeom)]
        self.dynamic = {KIND, *(n for n, *_ in self.props)}
        self.tick, self.epoch, self.pending = 0, 0., []
        self.idle = self.solve(np.zeros(5))
        d.ctrl[:] = self.idle
        # Settle the closed linkage before the first frame, then reuse its
        # equilibrium on restart. Room props always restart at their export.
        mj.mj_step(m, d, nstep=5 * HZ)
        self.neutral = d.qpos[:m.nq - 7 * len(self.props)].copy()

    def limits_for(self, limits):
        return dict(robot_kind=KIND, gestures=list(CLIPS), units="rad",
                    joints=[dict(name=n, min=float(lo), max=float(hi))
                            for n, (lo, hi) in zip(MOTORS, self.limits)],
                    move_columns=["pitch", "roll", "yaw", "right_antenna", "left_antenna"])

    def solve(self, offsets):
        pitch, roll, yaw, right, left = offsets
        pose = np.eye(4)
        q = np.empty(4)
        # Upstream create_head_pose uses extrinsic xyz (Rz @ Ry @ Rx).
        # MuJoCo uses uppercase letters for fixed axes.
        mj.mju_euler2Quat(q, np.array([roll, pitch, yaw]), "XYZ")
        mat = np.empty(9)
        mj.mju_quat2Mat(mat, q)
        pose[:3, :3] = mat.reshape(3, 3)
        pose[2, 3] = self.height
        ctrl = np.array([yaw, *self.ik.inverse_kinematics(pose.tolist(), float(yaw)), -right, -left])
        if not np.isfinite(ctrl).all() or (ctrl < self.limits[:, 0]).any() or (ctrl > self.limits[:, 1]).any():
            raise ValueError("Outside Reachy Mini motor limits")
        return ctrl

    def refused(self, move):
        frames = move.get("frames")
        if not isinstance(frames, list) or not frames or type(move.get("step_ms")) is not int or move["step_ms"] <= 0:
            return "Expected move frames and a positive step_ms"
        for i, frame in enumerate(frames):
            if not isinstance(frame, list) or len(frame) != 5 or any(type(x) is not int or abs(x) > 2048 for x in frame):
                return f"Invalid Reachy Mini frame {i}"
            try:
                self.solve(np.array(frame) * _RADIANS_A_COUNT)
            except (ValueError, RuntimeError):
                return f"Frame {i} exceeds Reachy Mini motor limits. Reduce its angles."

    @property
    def time(self):
        return self.epoch + self.tick / HZ

    @property
    def next_sample(self):
        return math.ceil((self.tick * 30 // HZ + 1) * HZ / 30) / HZ

    def reset(self, starting=False):
        d = self.data
        mj.mj_resetData(self.model, d)
        d.qpos[:len(self.neutral)] = self.neutral
        d.ctrl[:] = self.idle
        mj.mj_forward(self.model, d)
        self.sleeping = self._supported()
        self.epoch = self.time if starting else 0.
        self.tick, self.last_contact, self.touching = 0, {}, set()
        if not starting:
            self.pending.clear()
            self.body._motion = None
            self.body._mood_now = ("resting", 0.)
            self.body._face = (0., 0., 0.)
        self.publish()

    def target(self):
        motion = self.body._motion
        if motion is None:
            yaw, pitch, until = self.body._face
            return self.solve((pitch, 0., -yaw, 0., 0.)) if self.time < until else self.idle
        start, delay, what, duration = motion
        t = max(0., self.time - start - delay)
        if isinstance(what, dict):
            frames = what["frames"]
            at = min(1000 * t / what["step_ms"], len(frames) - 1)
            i = int(at)
            a, b = np.asarray(frames[i]), np.asarray(frames[min(i+1, len(frames)-1)])
            return self.solve((a + (at-i) * (b-a)) * _RADIANS_A_COUNT)
        if what not in CLIPS or not duration:
            return self.idle
        peak, cycles = CLIPS[what]
        phase = min(1., t / duration)
        return self.solve(np.radians(peak) * math.sin(2 * math.pi * cycles * phase))

    def advance(self, target):
        m, d = self.model, self.data
        while self.tick < int(target * HZ + 1e-7):
            if self.tick % 10 == 0:
                try:
                    d.ctrl[:] = self.target()
                except (ValueError, RuntimeError):
                    # Two reachable poses need not have a reachable midpoint.
                    # Hold the last feasible target until the path re-enters.
                    pass
            mj.mj_step(m, d)
            self.tick += 1
            if self.pending:
                self.complete()
            self.contacts()
            for pose, speed in self.sleeping.values():
                d.qpos[pose] = m.qpos0[pose]
                d.qvel[speed] = d.qacc_warmstart[speed] = 0
            if self.tick * 30 % HZ < 30:
                mj.mj_kinematics(m, d)
                mj.mj_camlight(m, d)
                self.publish()

    def contacts(self):
        touching = set()
        for i, j in self.data.contact.geom:
            a, b = self.names[i], self.names[j]
            if b == KIND or a not in self.dynamic:
                a, b = b, a
            if b != "booth":
                self.sleeping.pop(a, None)
                self.sleeping.pop(b, None)
            if a != KIND and b not in self.dynamic and b != "floor":
                continue
            pair = (a, b)
            if pair not in self.touching and pair not in touching and self.time - self.last_contact.get(pair, -1) > .25:
                self.last_contact[pair] = self.time
                self.bridge.emit("world/contact", dict(t=self.tick / HZ, a=a, b=b,
                                                      event="fell" if b == "floor" else "hit"))
            touching.add(pair)
        self.touching = touching

    def relative(self, p, q):
        return dict(position=(self.rotation @ (p - self.origin)).tolist(),
                    quaternion=_xyzw(_product(self.inverse, q)))

    def publish(self):
        d = self.data
        t = self.tick / HZ
        objects = [dict(id=n, position=p.tolist(), quaternion=_xyzw(q)) for n, p, q in self.props]
        self.bridge.emit("world/poses", dict(t=t, objects=objects), keep=True)
        cam = d.cam("eye_camera")
        self.bridge.emit("body/joint_states", dict(
            t=t, robot_kind=KIND, name=list(MOTORS), position=d.qpos[self.q].tolist(),
            velocity=d.qvel[self.v].tolist(), effort=d.actuator_force.tolist(), commanded=d.ctrl.tolist(),
            poses=[dict(id=n, **self.relative(d.xpos[i], d.xquat[i])) for n, i in self.bodies],
            camera=self.relative(cam.xpos, _quat(cam.xmat)), mount=self.mount), keep=True)
