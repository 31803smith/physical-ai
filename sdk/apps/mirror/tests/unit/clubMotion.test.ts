import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Group } from 'three';
import { angles, drawBodies, LiveMotion } from '../../src/viewer/clubMotion.ts';

test('world/poses uses centres and XYZW, seeks in either direction and never moves scenery', () => {
  const root = new Group(), cup = new Group(), deck = new Group();
  cup.name = 'cup'; deck.name = 'mixer'; root.add(cup, deck);
  const frame = (t: number, x: number, quaternion: number[]) => ({
    t, objects: ['cup', 'mixer'].map(id => ({ id, position: [x, .2, 1], quaternion })),
  });
  const frames = [frame(0, 0, [0, 0, 0, 1]), frame(.04, 1, [0, 1, 0, 0])];
  drawBodies(root, frames, .02);
  assert.deepEqual(cup.position.toArray(), [.5, .2, 1]);
  assert.ok(Math.abs(cup.quaternion.y - Math.SQRT1_2) < 1e-6);
  assert.deepEqual(deck.position.toArray(), [0, 0, 0]);
  drawBodies(root, frames, 2);
  assert.equal(cup.position.x, 1);
  drawBodies(root, frames, 0);
  assert.equal(cup.position.x, 0);
  const live = new LiveMotion();
  live.pushBodies(frames[1]); live.draw(root);
  assert.equal(cup.position.x, 1);
  live.pushBodies(frames[0]); live.draw(root);
  assert.equal(cup.position.x, 0);
});

test('recorded joints interpolate between samples and hold between gestures', () => {
  const poses = [{ t: 0, position: [1,2] }, { t: .04, position: [3,4] }, { t: 5, position: [1,0] }];
  assert.deepEqual(angles(poses, .02), [2,3]);
  assert.deepEqual(angles(poses, 3), [3,4]);
  assert.deepEqual(angles(poses, 5), [1,0]);
});

test('a throttled 4x room keeps moving between 30 Hz samples and resets both tracks', () => {
  const live = new LiveMotion(), cup = new Group(), root = new Group();
  live.setSpeed(4);
  cup.name = 'cup'; root.add(cup);
  const sample = (t: number, ms: number) => {
    live.pushJoints({ t, name: ['pan'], position: [t] }, ms);
    live.pushBodies({ t, objects: [{ id: 'cup', position: [t,0,0], quaternion: [0,0,0,1] }] }, ms);
  };
  let last = 0;
  for (let frame = 0; frame < 240; frame++) {
    const ms = frame * 1000 / 60;
    if (frame % 2 === 0) sample(frame / 60, ms);
    const pose = live.advance(ms);
    live.draw(root);
    if (frame > 120) {
      assert.ok(cup.position.x > last && cup.position.x - last < .021);
      assert.equal(cup.position.x, pose?.position?.[0]);
    }
    last = cup.position.x;
  }
  sample(0, 4100);
  live.draw(root);
  assert.equal(cup.position.x, 0);
  assert.equal(live.advance(4100)?.position?.[0], 0);
});

test('joints and props stay together through batched delivery, stalls and a new run', () => {
  for (const speed of [1, 4]) {
    const live = new LiveMotion(), cup = new Group(), root = new Group();
    live.setSpeed(speed);
    cup.name = 'cup'; root.add(cup);
    const send = (t: number, now: number) => {
      live.pushBodies({ t, objects: [{ id: 'cup', position: [t,0,0], quaternion: [0,0,0,1] }] }, now);
      live.pushJoints({ t, name: ['pan'], position: [t] }, now);
    };
    let last = 0;
    for (let frame = 0; frame < 120; frame++) {
      const ms = frame * 1000 / 60;
      // Three 30 Hz messages arrive together every 100 ms at 1x.
      if (frame % 6 === 0) {
        for (let n = frame ? 1 : 0; n <= (frame ? 3 * speed : 0); n++) {
          send(frame ? ((frame - 6) * speed / 60 + n / 30) : 0, ms);
        }
      }
      const x = live.advance(ms)!.position![0];
      live.draw(root);
      assert.ok(Math.abs(cup.position.x - x) < 1e-7);
      assert.ok(x >= last && x - last < .019 * speed);
      if (frame > 12) assert.ok(x > last);
      last = x;
    }
    assert.ok(Math.abs(live.advance(2500)!.position![0] - 1.9 * speed) < 1e-7);
    assert.equal(live.advance(2600), undefined);
    live.draw(root);
    assert.ok(Math.abs(cup.position.x - 1.9 * speed) < 1e-7);
    send(0, 2700);
    assert.equal(live.advance(2700)!.position![0], 0);
    live.draw(root);
    assert.equal(cup.position.x, 0);
  }
});

test('authored rooms move only their own declared loose objects in live view and replay', () => {
  const root = new Group(), parcel = new Group(), cup = new Group();
  parcel.name = 'parcel'; cup.name = 'cup'; root.add(parcel, cup);
  const allowed = new Set(['parcel']);
  const frame = { t: .1, objects: ['parcel', 'cup'].map(id => ({
    id, position: [2, 1, 3], quaternion: [0, 0, 0, 1],
  })) };
  const motion = new LiveMotion(allowed);
  motion.pushBodies(frame);
  motion.draw(root);
  assert.deepEqual(parcel.position.toArray(), [2, 1, 3]);
  assert.equal(cup.position.x, 0);
  parcel.position.set(0, 0, 0);
  drawBodies(root, [frame], .1, allowed);
  assert.deepEqual(parcel.position.toArray(), [2, 1, 3]);
  assert.equal(cup.position.x, 0);
});
