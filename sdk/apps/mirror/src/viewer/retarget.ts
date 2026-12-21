// Copies a pose from Mirror's person (person.glb, posed by place() in person.ts) onto another rigged model: one of
// Quaternius's CC0 characters (public/mirror/people), whose "Ultimate Modular" armature has other bone names, other
// bone axes and a few bones elsewhere in the tree (the feet hang off the root, the legs off Body, not Hips).
//
// Once: the target's arms are turned so each bone points the way the person's does in their T-pose (both rest in a
// T-pose, near enough). That is the target's "matched rest".
// Each frame: every mapped bone gets the person's turn from their rest, in model space, on its matched rest:
//   targetModel = (sourceModel * sourceRestModel^-1) * targetMatchedRestModel, then local through its parent.
// The hips go where the person's hip joints are (scaled to the target's size); each foot stays on its shin's end.
import * as T from 'three';

const SIDES = [['_l', '.L'], ['_r', '.R']] as const;
/** Mirror's person's bone -> the CC0 armature's. (pelvis drives Body, which carries the legs, and Hips.) */
const MAP: [string, string][] = [
  ['pelvis', 'Body'], ['pelvis', 'Hips'], ['spine_01', 'Abdomen'], ['spine_02', 'Torso'], ['spine_03', 'Chest'],
  ['neck_01', 'Neck'], ['head', 'Head'],
  ...SIDES.flatMap(([s, d]) => [
    ['clavicle', 'Shoulder'], ['upperarm', 'UpperArm'], ['lowerarm', 'LowerArm'], ['hand', 'Wrist'],
    ['thigh', 'UpperLeg'], ['calf', 'LowerLeg'], ['foot', 'Foot'],
    ...['index', 'middle', 'ring', 'pinky', 'thumb'].flatMap(f => [1, 2, 3].map(i =>
      [`${f}_0${i}`, `${f[0].toUpperCase()}${f.slice(1)}${i}`])),
  ].map(([a, b]) => [a + s, b + d] as [string, string])),
];
/** The arms turned to the person's T-pose, each bone to its next joint: [source, its child, target, its child]. (Not
 * the legs: the person's stand a little apart at rest, and so would the target's, wide on a narrow-hipped character.) */
const ALIGN: [string, string, string, string][] = SIDES.flatMap(([s, d]) => [
  ['upperarm', 'lowerarm', 'UpperArm', 'LowerArm'], ['lowerarm', 'hand', 'LowerArm', 'Wrist'], ['hand', 'middle_01', 'Wrist', 'Middle1'],
].map(([a, b, c, e]) => [a + s, b + s, c + d, e + d] as [string, string, string, string]));

/** A node's matrix in its model's space (the model's root left out). */
function inModel(root: T.Object3D, node: T.Object3D, out = new T.Matrix4()) {
  return out.copy(root.matrixWorld).invert().multiply(node.matrixWorld);
}
const quat = (m: T.Matrix4) => { const p = new T.Vector3(), q = new T.Quaternion(), s = new T.Vector3(); m.decompose(p, q, s); return q; };

/** `source` and `target` fresh from their files, in their rest poses. Returns update(), which poses the target as the
 * source is now, and `base`, the target's size against the source's (its hips as high as the person's): the caller puts
 * the target where the source is, scaled by `base` times the look's height. */
export function retarget(source: T.Object3D, target: T.Object3D) {
  // (three.js drops the dots from node names as it loads them: UpperLeg.L is UpperLegL)
  const named = (root: T.Object3D) => {
    const map = new Map<string, T.Object3D>(), key = (name: string) => name.replace(/\./g, '');
    root.traverse(n => { map.set(key(n.name), n); });
    return { get: (name: string) => map.get(key(name)), has: (name: string) => map.has(key(name)) };
  };
  const src = named(source), dst = named(target);
  const pairs = MAP.filter(([a, b]) => src.has(a) && dst.has(b)).map(([a, b]) => ({ from: src.get(a)!, to: dst.get(b)! }));
  for (const [map, names] of [[src, ['pelvis', 'thigh_l', 'thigh_r']], [dst, ['Body', 'UpperLeg.L', 'UpperLeg.R', 'LowerLeg.L', 'LowerLeg.R', 'Foot.L', 'Foot.R']]] as const)
    for (const name of names) if (!map.has(name)) throw Error(`retarget: no ${name}`);
  source.updateMatrixWorld(true);
  target.updateMatrixWorld(true);
  const m = new T.Matrix4(), m2 = new T.Matrix4();
  const position = (root: T.Object3D, node: T.Object3D) => new T.Vector3().setFromMatrixPosition(inModel(root, node, m));

  // The matched rest: each limb turned (root to tips) to point as the person's does.
  for (const [a, b, c, e] of ALIGN) {
    const [sa, sb, dc, de] = [src.get(a), src.get(b), dst.get(c), dst.get(e)];
    if (!sa || !sb || !dc || !de) continue;
    const want = position(source, sb).sub(position(source, sa)).normalize();
    const have = position(target, de).sub(position(target, dc)).normalize();
    const turn = new T.Quaternion().setFromUnitVectors(have, want);
    const modelQ = turn.multiply(quat(inModel(target, dc, m)));
    dc.quaternion.copy(quat(inModel(target, dc.parent!, m)).invert().multiply(modelQ));
    target.updateMatrixWorld(true);
  }
  const sourceRest = new Map(pairs.map(({ from }) => [from, quat(inModel(source, from, m)).invert()]));
  const targetRest = new Map(pairs.map(({ to }) => [to, quat(inModel(target, to, m))]));
  const local = new Map<T.Object3D, T.Quaternion>();
  target.traverse(n => { local.set(n, n.quaternion.clone()); });

  // How high the hips are: the person's hip joints (their middle) against the target's.
  const mid = (root: T.Object3D, a: T.Object3D, b: T.Object3D) => position(root, a).add(position(root, b)).multiplyScalar(0.5);
  const base = mid(source, src.get('thigh_l')!, src.get('thigh_r')!).y / mid(target, dst.get('UpperLeg.L')!, dst.get('UpperLeg.R')!).y;
  const body = dst.get('Body')!;
  const legs = dst.get('UpperLeg.L')!.position.clone().add(dst.get('UpperLeg.R')!.position).multiplyScalar(0.5);   // (in Body's frame)
  // Each foot on its shin: where it sits in the shin's frame, at rest.
  const feet = (['.L', '.R'] as const).map(d => {
    const foot = dst.get('Foot' + d)!, shin = dst.get('LowerLeg' + d)!;
    return { foot, shin, at: new T.Vector3().setFromMatrixPosition(inModel(target, shin, m).invert().multiply(inModel(target, foot, m2))) };
  });

  const mapped = new Map(pairs.map(p => [p.to, p.from]));
  const order: T.Object3D[] = [];
  target.traverse(n => { if (n !== target) order.push(n); });
  const modelQ = new Map<T.Object3D, T.Quaternion>([[target, new T.Quaternion()]]);
  for (const n of order) modelQ.set(n, new T.Quaternion());
  const sourceQ = new T.Quaternion(), rootQ = new T.Quaternion(), v = new T.Vector3(), scale = new T.Vector3();
  const worldQ = (node: T.Object3D, out: T.Quaternion) => { node.matrixWorld.decompose(v, out, scale); return out; };

  function update() {
    source.updateMatrixWorld(true);
    worldQ(source, rootQ).invert();
    for (const n of order) {
      const parentQ = modelQ.get(n.parent!)!;
      const q = modelQ.get(n)!;
      const from = mapped.get(n);
      if (from) {
        // (the person's turn from rest, in model space, on the target's matched rest)
        q.copy(rootQ).multiply(worldQ(from, sourceQ)).multiply(sourceRest.get(from)!).multiply(targetRest.get(n)!);
        n.quaternion.copy(parentQ).invert().multiply(q);
      } else {
        n.quaternion.copy(local.get(n)!);
        q.copy(parentQ).multiply(n.quaternion);
      }
    }
    // The hips: the target's hip joints where the person's are (in the target's units).
    const want = mid(source, src.get('thigh_l')!, src.get('thigh_r')!).divideScalar(base);
    target.updateMatrixWorld(true);
    const inParent = inModel(target, body.parent!, m).invert();
    body.position.copy(want.applyMatrix4(inParent)).sub(v.copy(legs).applyQuaternion(body.quaternion));
    // The feet (children of the armature's root): on their shins' ends.
    target.updateMatrixWorld(true);
    for (const { foot, shin, at } of feet) {
      foot.position.copy(at).applyMatrix4(shin.matrixWorld).applyMatrix4(m.copy(foot.parent!.matrixWorld).invert());
    }
  }
  return { update, base };
}
