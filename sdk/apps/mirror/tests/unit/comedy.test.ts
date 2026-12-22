import assert from 'node:assert/strict';
import { test } from 'node:test';
import { effect } from '../../src/viewer/comedy.ts';

function clip(topic: string, value: Record<string, unknown>, t = 2) {
  return effect({ topic, value, t })?.clip;
}

test('laughter sizes and groans follow the recorded audience, not the lamp', () => {
  const topic = 'crowd/laughter';
  assert.deepEqual([0, .2, .5, .8].map(level => clip(topic, { kind: 'laugh', level })),
    [undefined, 'chuckle', 'laugh', 'roar']);
  assert.equal(clip(topic, { kind: 'groan', level: .4 }), 'groan');
  assert.equal(clip(topic, { kind: 'laugh', duration_s: 0 }), undefined);
  assert.equal(clip('comedy/sound', { kind: 'laugh' }), undefined);
  assert.equal(clip('comedy/sound', { kind: 'https://example.com' }), undefined);
  assert.equal(clip('voice/heard', { text: 'laugh' }), undefined);
});

test('the three accents are separate from physics and audience reactions', () => {
  for (const kind of ['rimshot', 'drumroll', 'sting']) assert.equal(clip('comedy/sound', { kind }), kind);
  assert.equal(clip('world/contact', { a: 'mic-stand', b: 'lamp', event: 'hit' }), 'mic');
  assert.equal(clip('world/contact', { a: 'lamp', b: 'glass', event: 'hit' }), 'glass');
  assert.equal(clip('world/contact', { a: 'stool', b: 'floor', event: 'fell' }), 'thud');
  assert.equal(clip('world/contact', { a: 'glass', b: 'floor', event: 'stop' }), undefined);
});
