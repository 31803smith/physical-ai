import { Quaternion, Vector3, type Object3D } from 'three';

import type { Frames, Transform } from './reachy';

type Body = { id: string; position: number[]; quaternion: number[] };
export type Physics = { t: number; objects: Body[] };
type Pose = Frames & { t: number; position?: number[] };

// A repeated stationary sample may be omitted. Never drift toward a move
// across a long silence, or interpolate across a restart.
export function bracket<T extends { t: number }>(frames: T[], time: number) {
  let lo = 0, hi = frames.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (frames[mid].t <= time) lo = mid + 1;
    else hi = mid;
  }
  const a = frames[Math.max(0, lo - 1)], b = frames[lo] ?? a;
  const dt = b && a ? Math.min(.1, b.t - a.t) : 0;
  return { a, b, mix: dt > 0 ? Math.max(0, 1 - (b.t - time) / dt) : 0 };
}

export function angles(frames: Pose[], time: number) {
  const { a, b, mix } = bracket(frames, time);
  const next = b?.position;
  if (!next || !mix) return a?.position;
  return a?.position?.map((x, i) => x + mix * (next[i] - x));
}

// Live playback and scrubbing must sample the head, eye and passive
// links at the same instant as the motor angles and loose bodies.
export function jointsAt(frames: Pose[], time: number) {
  const position = angles(frames, time);
  const {a,b,mix} = bracket(frames,time);
  if (!a?.poses) return { position };
  function blend(from: Transform, to?: Transform) {
    if (!mix || !to) return from;
    return {
      position: new Vector3().fromArray(from.position).lerp(xyz.fromArray(to.position), mix).toArray(),
      quaternion: new Quaternion().fromArray(from.quaternion).slerp(rotation.fromArray(to.quaternion), mix).toArray(),
    };
  }
  return { position, mount: a.mount, camera: a.camera && blend(a.camera, b.camera),
    poses: a.poses.map(p => ({ ...blend(p, b.poses?.find(next => next.id === p.id)), id: p.id })) };
}

const xyz = new Vector3(), rotation = new Quaternion();
const ids = new Set(['headphones', 'water', 'cup', 'brush']);
function valid(body: Body, allowed: ReadonlySet<string>) {
  return body && allowed.has(body.id) && Array.isArray(body.position) && body.position.length === 3 &&
    body.position.every(Number.isFinite) && Array.isArray(body.quaternion) &&
    body.quaternion.length === 4 && body.quaternion.every(Number.isFinite);
}

// MuJoCo exports metre coordinates and XYZW rotations in the room's axes.
// Bodies are direct children with their pivots at the reported centres.
export function drawBodies(root: Object3D | undefined, frames: Physics[], time: number, allowed: ReadonlySet<string> = ids) {
  if (!root || !frames.length) return;
  const { a, b, mix } = bracket(frames, time);
  for (const from of a.objects) {
    if (!valid(from, allowed)) continue;
    const mesh = root.children.find(m => m.name === from.id);
    if (!mesh) continue;
    mesh.position.fromArray(from.position);
    mesh.quaternion.fromArray(from.quaternion).normalize();
    const to = mix && b.objects.find(o => o.id === from.id);
    if (to && valid(to, allowed)) {
      mesh.position.lerp(xyz.fromArray(to.position), mix);
      mesh.quaternion.slerp(rotation.fromArray(to.quaternion).normalize(), mix);
    }
  }
}

export type JointSample = Frames & { t: number; position: number[]; name: string[] };

// Both topics share a simulation clock. Keep 100 ms of wall time in hand
// so several messages delivered together still play at their original spacing.
export class LiveMotion {
  private readonly allowed: ReadonlySet<string>;
  constructor(allowed: ReadonlySet<string> = ids) { this.allowed = allowed; }
  private readonly joints: JointSample[] = [];
  private readonly bodies: Physics[] = [];
  private speed = 1;
  private pace = 1;
  private anchor?: { wall: number; sim: number };
  private time = 0;
  private stamp = 0;
  private latest = -Infinity;
  private settled = false;

  setSpeed(speed: number) {
    if (!Number.isFinite(speed) || speed <= 0 || this.speed === speed) return;
    this.speed = this.pace = speed;
    this.anchor = undefined;
  }

  private append<T extends { t: number }>(frames: T[], sample: T, now: number) {
    const last = frames.at(-1);
    if (last && sample.t < last.t) {
      this.joints.length = this.bodies.length = 0;
      this.latest = -Infinity;
    } else if (last && sample.t === last.t) {
      frames.pop();
    }
    if (!Number.isFinite(this.latest) || sample.t - this.latest > this.speed * .5) {
      this.anchor = undefined;
      this.pace = this.speed;
      this.time = sample.t - .1 * this.speed;
      this.stamp = now;
    }
    this.latest = Math.max(this.latest, sample.t);
    this.settled = false;
    frames.push(sample);
    if (frames.length > 32) frames.shift();
  }

  pushJoints(sample: JointSample, now = performance.now()) {
    this.append(this.joints, sample, now);
  }

  pushBodies(message: unknown, now = performance.now()) {
    const sample = message as Physics;
    if (Number.isFinite(sample?.t) && Array.isArray(sample.objects)) this.append(this.bodies, sample, now);
  }

  // Correct clock drift gently. Hold the last known pose on a stall and
  // bound the backlog when returning from a suspended tab.
  advance(now = performance.now()) {
    if (this.settled || !Number.isFinite(this.latest)) return;
    const dt = Math.max(0, now - this.stamp) / 1000;
    this.stamp = now;
    // Under load the simulator can advance more slowly than requested.
    // Measure complete batches at draw time, not the gaps between packets.
    const start = this.anchor;
    if (!start || now - start.wall >= 500) {
      if (start && now - start.wall < 1000 && this.latest > start.sim) {
        const actual = (this.latest - start.sim) * 1000 / (now - start.wall);
        this.pace = actual < .9 * this.speed ? actual : this.speed;
      }
      this.anchor = { wall: now, sim: this.latest };
    }
    const delay = (this.latest - this.time) / this.pace;
    const correction = Math.max(-.08, Math.min(.08, (delay - .1) * 2));
    this.time = Math.min(this.latest, Math.max(this.latest - .2 * this.pace,
      this.time + dt * this.pace * (1 + correction)));
    // Stop refreshing the lamp’s last-heard time when the stream goes quiet.
    this.settled = this.time === this.latest;
    const pose = this.joints.at(-1);
    return pose ? { name: pose.name, ...jointsAt(this.joints, this.time) } : undefined;
  }

  draw(root: Object3D | undefined) {
    drawBodies(root, this.bodies, this.time, this.allowed);
  }
}
