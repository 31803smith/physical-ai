import assert from 'node:assert/strict';
import { test } from 'node:test';
import { PerspectiveCamera, Vector3 } from 'three';
import { ReachyModel } from '../../src/viewer/reachy.ts';
import { jointsAt, LiveMotion } from '../../src/viewer/clubMotion.ts';

const origin = { position: [0,0,0], quaternion: [0,0,0,1] };
const eye = { ...origin, position: [.1,.2,.3], fovy: 80 };

test('base axes and mount compose once, in metres, for both a link and the camera', () => {
  const json = new TextEncoder().encode(JSON.stringify({
    meshes: [], bodies: { link: { ...origin, parts: [] } }, camera: eye,
  }));
  const buffer = new ArrayBuffer(4 + json.length);
  new DataView(buffer).setUint32(0, json.length, true);
  new Uint8Array(buffer, 4).set(json);
  const model = new ReachyModel(buffer);
  assert.equal(model.root.visible, false);
  const mount = { position: [1,2,3], quaternion: [0,-Math.SQRT1_2,0,Math.SQRT1_2] };
  model.update({ mount, poses: [{ id: 'link', ...eye }] });
  assert.equal(model.root.visible, true);
  const camera = new PerspectiveCamera();
  model.look(camera);
  const expected = new Vector3(1.1,2.3,2.8);
  assert.ok(camera.position.distanceTo(expected) < 1e-9);
  assert.ok(model.root.getObjectByName('link')!.getWorldPosition(new Vector3()).distanceTo(expected) < 1e-9);
  assert.ok(camera.getWorldDirection(new Vector3()).distanceTo(new Vector3(0,-1,0)) < 1e-9);
});

test('replay blends by body id, keeps camera in sync and respects backward seeks', () => {
  const link = { id: 'link', ...origin }, other = { id: 'other', ...origin };
  const end = { position: [0,1,0], quaternion: [0,0,1,0] };
  const start = { name: ['motor'], position: [0], t: 0, poses: [link, other], camera: origin, mount: origin };
  const frames = [start, { ...start, t: .1, position: [1], poses: [other, { ...link, ...end }], camera: end }];
  const half = jointsAt(frames, .05);
  assert.deepEqual(half.position, [.5]);
  assert.deepEqual(half.poses?.[0].position, [0,.5,0]);
  assert.deepEqual(half.poses?.[0].quaternion, half.camera?.quaternion);
  assert.ok(Math.abs(half.camera!.quaternion[2] - Math.SQRT1_2) < 1e-9);
  assert.deepEqual(jointsAt(frames, 0).poses, start.poses);
  const live = new LiveMotion();
  live.pushJoints(start, 0);
  assert.deepEqual(live.advance(0)?.mount, origin);
});
