import assert from 'node:assert/strict';
import { test } from 'node:test';
import { notesOf, SOUNDS_LIKE, TRACK_S } from '../../src/viewer/clubtrack.ts';

test('each club title produces a repeatable, ordered set of playable notes', () => {
  for (const [title, feel] of Object.entries(SOUNDS_LIKE)) {
    const song = { title, feel, bpm: 118, drops: [14], energy: Array(30).fill(6) };
    const notes = notesOf(song);
    assert.deepEqual(notesOf(song), notes);
    assert.ok(notes.length > 0);
    assert.ok(notes.some(note => note.kind === 'boom'));
    for (const [i, note] of notes.entries()) {
      assert.ok(note.t >= 0 && note.t < TRACK_S && (!i || notes[i-1].t <= note.t));
      assert.ok(Number.isFinite(note.gain));
    }
  }
});
