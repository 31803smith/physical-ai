// The DJ club's crowd: the CC0 characters (public/mirror/people), each drawn as one mesh and danced by code to the beat.
// How hard they dance is the room's energy: they stand and nod, then groove and step, then put their hands up and jump.
// They are the room's own, not the sim's people (people.ts): nobody here talks to the lamp.
import * as T from 'three';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { characterModel } from '../person';

/** Where a dancer stands ([x, z], metres), which way they face (radians from +z), which character, and the colours of
    their top, skin and hair. */
export type Dancer = { at: [number, number]; facing: number; who: string; top: string; skin: string; hair: string; tall?: number };
const TOPS: Record<string, string[]> = {
  'casual-man': ['LightBrown'], 'business-man': ['Suit'], hoodie: ['Purple'], beach: ['LightBrown'], 'punk-man': ['Black'],
  'punk-woman': ['Pink'], 'casual-woman': ['White'], 'dress-woman': ['LimeGreen'],
};
const { sin, cos, PI, max, min } = Math;

/** A character's skinned parts joined into one mesh on one skeleton, each part's colour on its vertices (no model here has
    a texture): one draw a dancer, not ten. `tops`, `skins` and `hairs` are the vertices that take the dancer's own colours. */
function joined(source: T.Group, who: string) {
  const model = clone(source) as T.Group;
  model.updateMatrixWorld(true);
  const parts: T.SkinnedMesh[] = [];
  model.traverse(node => { if (node instanceof T.SkinnedMesh) parts.push(node); });
  const skeleton = parts[0].skeleton;
  const bones = new Map(skeleton.bones.map((bone, i) => [bone.name, i]));
  const total = parts.reduce((n, mesh) => n + mesh.geometry.getAttribute('position').count, 0);
  const position = new Float32Array(total * 3), normal = new Float32Array(total * 3), colour = new Float32Array(total * 3);
  const skinIndex = new Uint16Array(total * 4), skinWeight = new Float32Array(total * 4);
  const index: number[] = [], tops: [number, number][] = [], skins: typeof tops = [], hairs: typeof tops = [];
  const toFirst = new T.Matrix4(), turn = new T.Matrix3(), v = new T.Vector3();
  let at = 0;
  for (const mesh of parts) {
    const { geometry } = mesh, material = mesh.material as T.MeshStandardMaterial;
    const P = geometry.getAttribute('position'), N = geometry.getAttribute('normal');
    const J = geometry.getAttribute('skinIndex'), W = geometry.getAttribute('skinWeight');
    // (each part is stored in its own box's units, undone in its own inverse bind matrices: brought to the first part's)
    const same = bones.get(mesh.skeleton.bones[0].name)!;
    toFirst.copy(skeleton.boneInverses[same]).invert().multiply(mesh.skeleton.boneInverses[0]);
    turn.getNormalMatrix(toFirst);
    if (TOPS[who]?.includes(material.name) && /Body|Dress|Legs/.test(`${mesh.name} ${mesh.parent?.name ?? ''}`)) tops.push([at, at + P.count]);
    if (/^Skin/.test(material.name)) skins.push([at, at + P.count]);
    if (/^(Hair|Eyebrows|Beard|Moustache)/.test(material.name)) hairs.push([at, at + P.count]);
    for (let i = 0; i < P.count; i++) {
      v.fromBufferAttribute(P, i).applyMatrix4(toFirst).toArray(position, (at + i) * 3);
      v.fromBufferAttribute(N, i).applyMatrix3(turn).normalize().toArray(normal, (at + i) * 3);
      material.color.toArray(colour, (at + i) * 3);
      for (let k = 0; k < 4; k++) {
        skinIndex[(at + i) * 4 + k] = bones.get(mesh.skeleton.bones[J.getComponent(i, k)].name)!;
        skinWeight[(at + i) * 4 + k] = W.getComponent(i, k);
      }
    }
    const I = geometry.getIndex();
    for (let i = 0; i < (I ? I.count : P.count); i++) index.push(at + (I ? I.getX(i) : i));
    at += P.count;
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.BufferAttribute(position, 3));
  geometry.setAttribute('normal', new T.BufferAttribute(normal, 3));
  geometry.setAttribute('skinIndex', new T.BufferAttribute(skinIndex, 4));
  geometry.setAttribute('skinWeight', new T.BufferAttribute(skinWeight, 4));
  geometry.setIndex(index);
  for (const mesh of parts) mesh.removeFromParent();
  const body = new T.SkinnedMesh(geometry);
  body.name = 'dancer';
  body.bind(skeleton, new T.Matrix4());
  model.add(body);
  // The soles of these rigs differ by a few millimetres. Measure the bind
  // pose once per character, before the choreography starts lifting feet.
  model.updateMatrixWorld(true);
  const sole = new T.Box3().setFromObject(model, true).min.y;
  return { model, geometry, colour, tops, skins, hairs, sole };
}

// ------------------------------------------------------------------------------------------------- the moves
/** A pose: metres and radians. Arms: raise (-1.4 hanging, 0 out, 1.1 up), pitch (forward), elbow (bent). */
type Pose = { down: number; side: number; yaw: number; roll: number; lean: number; twist: number; nod: number;
  raiseL: number; raiseR: number; pitchL: number; pitchR: number; elbowL: number; elbowR: number;
  liftL: number; liftR: number; step: number; hop: number };
const ZERO: Pose = { down: 0, side: 0, yaw: 0, roll: 0, lean: 0, twist: 0, nod: 0, raiseL: 0, raiseR: 0, pitchL: 0, pitchR: 0,
  elbowL: 0, elbowR: 0, liftL: 0, liftR: 0, step: 0, hop: 0 };
const KEYS = Object.keys(ZERO) as (keyof Pose)[];
/** 1 on the beat, falling to 0 between. */
const hit = (b: number) => (0.5 + 0.5 * cos(2 * PI * b)) ** 1.6;

const MOVES: ((b: number, odd: number) => Partial<Pose>)[] = [
  // Standing about: weight on one leg, a small nod, a drink in one hand.
  (b, odd) => ({ down: 0.012 + 0.008 * hit(b), side: 0.02 * sin(PI * b / 4 + odd), nod: 0.05 + 0.07 * hit(b), roll: 0.015 * sin(PI * b / 4 + odd),
    raiseL: -1.36, raiseR: -1.3, pitchL: 0.08, pitchR: 0.25, elbowL: 0.22, elbowR: 1.75 }),
  // A groove: knees on the beat, hips side to side, forearms pumping by turns.
  (b) => ({ down: 0.02 + 0.045 * hit(b), side: 0.045 * sin(PI * b), yaw: 0.16 * sin(PI * b), twist: -0.3 * sin(PI * b), roll: 0.05 * sin(PI * b),
    lean: 0.07, nod: 0.05 + 0.16 * hit(b), raiseL: -1.12, raiseR: -1.12, pitchL: 0.35 + 0.22 * sin(PI * b), pitchR: 0.35 - 0.22 * sin(PI * b),
    elbowL: 1.45 + 0.25 * hit(b), elbowR: 1.45 + 0.25 * hit(b + 0.5) }),
  // Two-step: a step across and a tap, the arms swinging after it.
  (b) => ({ down: 0.03 + 0.03 * hit(b), side: 0.13 * sin(PI * b / 2), step: 0.11 * sin(PI * b / 2), yaw: 0.2 * sin(PI * b / 2), twist: 0.3 * sin(PI * b / 2 + 0.6),
    liftL: 0.07 * max(0, sin(PI * b / 2 + PI / 2)) * hit(b + 0.5), liftR: 0.07 * max(0, -sin(PI * b / 2 + PI / 2)) * hit(b + 0.5), roll: -0.06 * sin(PI * b / 2),
    nod: 0.1 * hit(b), raiseL: -0.95 + 0.15 * sin(PI * b), raiseR: -0.95 - 0.15 * sin(PI * b), pitchL: 0.3, pitchR: 0.3, elbowL: 1.2, elbowR: 1.2 }),
  // One fist in the air, punched on the beat.
  (b) => ({ down: 0.02 + 0.05 * hit(b), side: 0.03 * sin(PI * b), yaw: 0.12, twist: 0.12 + 0.1 * hit(b), lean: 0.04, nod: -0.12 + 0.18 * hit(b),
    raiseR: 0.95 + 0.25 * hit(b), elbowR: 1.25 * (1 - hit(b)) + 0.2, pitchR: 0.25, raiseL: -1.1, pitchL: 0.3, elbowL: 1.3 }),
  // Both hands up, swaying.
  (b) => ({ down: 0.025 + 0.045 * hit(b), side: 0.06 * sin(PI * b / 2), roll: 0.13 * sin(PI * b / 2), nod: -0.2 + 0.1 * hit(b), lean: -0.03,
    raiseL: 1.12 + 0.1 * sin(PI * b / 2), raiseR: 1.12 - 0.1 * sin(PI * b / 2), elbowL: 0.32, elbowR: 0.32, pitchL: 0.15, pitchR: 0.15 }),
  // Jumping.
  (b) => { const up = max(0, sin(2 * PI * b - PI / 2)); return { down: 0.1 * hit(b), hop: 0.15 * up, liftL: 0.05 * up, liftR: 0.05 * up, nod: -0.12,
    raiseL: 0.95 + 0.25 * up, raiseR: 0.95 + 0.25 * up, elbowL: 0.75 - 0.45 * up, elbowR: 0.75 - 0.45 * up, pitchL: 0.2, pitchR: 0.2 }; },
];
/** Which moves fit an energy, 0 to 1. */
const fitting = (energy: number) => energy < 0.18 ? [0] : energy < 0.4 ? [0, 1, 1] : energy < 0.65 ? [1, 2, 1, 3] : energy < 0.85 ? [1, 3, 4, 2] : [4, 5, 3, 5];

// ------------------------------------------------------------------------------------------------- one dancer's bones
/** Turns and moves a character's bones from a pose. A bone's own turn is said in the model's axes as it stands in its rest
    pose (x its left, y up, z ahead): local = parentRest^-1 * turn * rest, whatever the rig's own bone axes are. */
function puppet(model: T.Group) {
  model.updateMatrixWorld(true);
  const inverse = model.matrixWorld.clone().invert();
  const bone = (name: string) => { const found = model.getObjectByName(name); if (!found) throw Error(`dancer: no ${name}`); return found; };
  const restOf = (node: T.Object3D) => {
    const p = new T.Vector3(), q = new T.Quaternion(), s = new T.Vector3();
    inverse.clone().multiply(node.matrixWorld).decompose(p, q, s);
    return { p, q };
  };
  const joint = (name: string) => { const node = bone(name); const own = restOf(node); return { node, ...own, pre: restOf(node.parent!).q.invert() }; };
  const body = joint('Body'), hips = joint('Hips'), abdomen = joint('Abdomen'), chest = joint('Chest'), neck = joint('Neck'), head = joint('Head');
  const arms = (['L', 'R'] as const).map((side, i) => ({ sign: i ? -1 : 1, upper: joint(`UpperArm${side}`), lower: joint(`LowerArm${side}`) }));
  const legs = (['L', 'R'] as const).map((side, i) => {
    const thigh = joint(`UpperLeg${side}`), shin = joint(`LowerLeg${side}`), foot = joint(`Foot${side}`);
    return { sign: i ? -1 : 1, thigh, shin, foot, a: shin.p.distanceTo(thigh.p), b: foot.p.distanceTo(shin.p),
      along: shin.p.clone().sub(thigh.p).normalize(), below: foot.p.clone().sub(shin.p).normalize(), place: foot.node.position.clone() };
  });
  // (a move in the model's metres, in the frame the hips and the feet are placed in)
  const frame = new T.Matrix3().setFromMatrix4(inverse.clone().multiply(body.node.parent!.matrixWorld)).invert();
  const stood = body.node.position.clone();
  const e = new T.Euler(), d = new T.Quaternion(), dBody = new T.Quaternion(), dThigh = new T.Quaternion(), dShin = new T.Quaternion(), q = new T.Quaternion();
  const move = new T.Vector3(), hip = new T.Vector3(), ankle = new T.Vector3(), u = new T.Vector3(), ahead = new T.Vector3(), knee = new T.Vector3(), w = new T.Vector3();
  type Joint = typeof body;
  const set = (one: Joint, x: number, y: number, z: number, order: T.EulerOrder = 'YXZ') =>
    one.node.quaternion.copy(one.pre).multiply(d.setFromEuler(e.set(x, y, z, order))).multiply(one.q);
  return (p: Pose) => {
    // The hips: down and across, turned; the spine answers them.
    dBody.setFromEuler(e.set(0, p.yaw, p.roll * 0.6, 'YXZ'));
    body.node.quaternion.copy(body.pre).multiply(dBody).multiply(body.q);
    move.set(p.side, p.hop - p.down, 0);
    body.node.position.copy(stood).add(w.copy(move).applyMatrix3(frame));
    set(hips, 0, 0, 0);
    set(abdomen, p.lean, p.twist * 0.5, p.roll * 0.5);
    set(chest, p.lean * 0.6, p.twist * 0.5, -p.roll);
    set(neck, p.nod * 0.45, -p.twist * 0.5 - p.yaw * 0.5, -p.roll * 0.4);
    set(head, p.nod * 0.55, -p.twist * 0.3 - p.yaw * 0.4, 0);
    for (const { sign, upper, lower } of arms) {
      const raise = sign > 0 ? p.raiseL : p.raiseR, pitch = sign > 0 ? p.pitchL : p.pitchR, elbow = sign > 0 ? p.elbowL : p.elbowR;
      set(upper, -pitch, 0, sign * raise, 'XYZ');
      set(lower, 0, -sign * elbow, 0);
    }
    // The legs: each ankle is where its foot stands, and the knee bends ahead to reach it.
    for (const { sign, thigh, shin, foot, a, b, along, below, place } of legs) {
      hip.copy(thigh.p).sub(body.p).applyQuaternion(dBody).add(body.p).add(move);
      ankle.copy(foot.p);
      w.set(p.step, p.hop + (sign > 0 ? p.liftL : p.liftR), 0);
      ankle.add(w);
      foot.node.position.copy(place).add(w.applyMatrix3(frame));
      u.copy(ankle).sub(hip);
      const far = min(u.length(), (a + b) * 0.999);
      u.normalize();
      ahead.set(sign * 0.25, 0, 1).applyQuaternion(dBody);
      ahead.addScaledVector(u, -ahead.dot(u)).normalize();
      const c = T.MathUtils.clamp((a * a + far * far - b * b) / (2 * a * far), -1, 1);
      knee.copy(u).multiplyScalar(c).addScaledVector(ahead, Math.sqrt(1 - c * c));
      dThigh.setFromUnitVectors(along, knee);
      w.copy(u).multiplyScalar(far).addScaledVector(knee, -a).normalize();
      dShin.setFromUnitVectors(below, w);
      thigh.node.quaternion.copy(q.copy(dBody).multiply(body.q).invert()).multiply(dThigh).multiply(thigh.q);
      shin.node.quaternion.copy(q.copy(dThigh).multiply(thigh.q).invert()).multiply(dShin).multiply(shin.q);
    }
  };
}

// ------------------------------------------------------------------------------------------------- the crowd
export type Crowd = {
  root: T.Group;
  /** Dance: where the music is, in beats, the room's energy (0 to 1) and the frame's seconds. */
  update(beats: number, energy: number, dt: number): void;
  /** The coloured light behind them, on their edges. */
  rim(left: T.Color, right: T.Color, strength: number): void;
  /** How many are drawn. */
  show(count: number): void;
  /** Frees what their bones hold on the graphics card (kit.ts release does the rest). */
  dispose(): void;
};

export async function crowd(dancers: Dancer[], floor: number): Promise<Crowd> {
  const root = new T.Group();
  root.name = 'crowd';
  const uniforms = { rimL: { value: new T.Color('#ff2d9b') }, rimR: { value: new T.Color('#1fd4ff') } };
  const material = new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.82 });
  // (a light behind each of them: their edges glow in the colour of the side they are on)
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, uniforms);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform vec3 rimL;\nuniform vec3 rimR;')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        float edge = pow(1. - clamp(dot(normalize(vViewPosition), normal), 0., 1.), 2.6);
        totalEmissiveRadiance += edge * mix(rimL, rimR, smoothstep(-.5, .5, normal.x)) * (.35 + .65 * smoothstep(-.4, .8, normal.y)) * (.25 + diffuseColor.rgb);`);
  };
  material.customProgramCacheKey = () => 'dj-club-dancer';
  const kinds = new Map<string, ReturnType<typeof joined>>();
  for (const who of new Set(dancers.map(one => one.who))) {
    const source = await characterModel(who).catch(() => undefined);   // (one that can't load is left out: the rest dance)
    if (source) kinds.set(who, joined(source, who));
  }
  const all = dancers.flatMap((one, i) => {
    const kind = kinds.get(one.who);
    if (!kind) return [];
    const model = clone(kind.model) as T.Group;
    const mesh = model.getObjectByName('dancer') as T.SkinnedMesh;
    // (its own colours over the shared shape)
    const geometry = new T.BufferGeometry();
    for (const name of ['position', 'normal', 'skinIndex', 'skinWeight']) geometry.setAttribute(name, kind.geometry.getAttribute(name));
    geometry.setIndex(kind.geometry.getIndex());
    const colour = kind.colour.slice();
    for (const [ranges, own] of [[kind.tops, one.top], [kind.skins, one.skin], [kind.hairs, one.hair]] as const) {
      const tint = new T.Color(own);
      for (const [from, to] of ranges) for (let k = from; k < to; k++) tint.toArray(colour, k * 3);
    }
    geometry.setAttribute('color', new T.BufferAttribute(colour, 3));
    mesh.geometry = geometry;
    mesh.material = material;
    mesh.frustumCulled = false;
    mesh.castShadow = mesh.receiveShadow = false;
    mesh.raycast = () => undefined;          // (never in the way of the camera's choice of a place: stage.ts)
    const pose = puppet(model);
    const tall = one.tall ?? 1;
    model.position.set(one.at[0], floor - kind.sole * tall, one.at[1]);
    model.rotation.y = one.facing;
    model.scale.multiplyScalar(tall);
    root.add(model);
    const weights = MOVES.map(() => 0);
    weights[0] = 1;
    return [{ model, mesh, pose, weights, odd: i * 2.4, late: 0.03 * ((i * 7) % 5) - 0.04, size: 0.85 + 0.06 * ((i * 5) % 6) }];
  });
  const now = { ...ZERO };
  return {
    root,
    update(beats, energy, dt) {
      all.forEach((one, i) => {
        if (!one.model.visible) return;
        const fits = fitting(energy), turn = Math.floor(beats / 16 + i * 0.37);       // (a new move about every four bars)
        const chosen = fits[Math.abs((turn * 7 + i * 5) % fits.length)];
        const ease = 1 - Math.exp(-3.5 * dt);
        let sum = 0;
        for (let m = 0; m < MOVES.length; m++) sum += one.weights[m] += (+(m === chosen) - one.weights[m]) * (dt ? ease : 1);
        for (const key of KEYS) now[key] = 0;
        MOVES.forEach((move, m) => {
          if (one.weights[m] < 0.01) return;
          const pose = move(beats - one.late + (i % 2 ? 0 : 1), one.odd) as Record<string, number>;
          for (const key in pose) now[key as keyof Pose] += pose[key] * one.weights[m] / sum;
        });
        now.down *= one.size; now.side *= one.size;
        one.pose(now);
      });
    },
    rim(left, right, strength) {
      uniforms.rimL.value.copy(left).multiplyScalar(strength);
      uniforms.rimR.value.copy(right).multiplyScalar(strength);
    },
    show(count) { all.forEach((one, i) => { one.model.visible = i < count; }); },
    dispose() { for (const { mesh } of all) mesh.skeleton.dispose(); },
  };
}
