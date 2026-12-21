import { test } from 'node:test';
import assert from 'node:assert/strict';
import { practiceCast } from '../../src/viewer/practiceCast.ts';

const scene = { name: 'fork', place: {
  spots: { door: [1, 2] },
  people: [{ id: 'first', at: 'door' }, { id: 'later', at: 'away' }],
} };
const final = { scene: 'fork', moment: 'night', playing: false, people: [] };

test('a retained final stage shows the opening cast without changing the recording', () => {
  assert.deepEqual(practiceCast(scene, final), { ...final, people: [
    { id: 'first', at: [1, 2], pose: 'stand', speaking: false },
  ] });
  assert.deepEqual(final.people, []);
});

test('manual, live, paused and unrelated stages are left alone', () => {
  for (const fields of [{ moment: null }, { playing: true }, { paused: true }, { scene: 'elsewhere' }]) {
    const stage = { ...final, ...fields };
    assert.equal(practiceCast(scene, stage), stage);
  }
});
