import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Link } from '../../src/link.ts';
import { lampEye, type EyePreview } from '../../src/viewer/eye.ts';

test('the local pane shows the JPEG sent to the simulator and clears it on camera takeover', t => {
  let tick!: () => void, receive!: (source: unknown) => void;
  const sent: { topic: string; body: { id?: string; data?: string; frame_id?: string } }[] = [];
  const link = {
    state: { phase: 'open' },
    subscribe(topic: string, read: typeof receive) {
      assert.equal(topic, 'sim/camera/source');
      receive = read;
      return () => {};
    },
    publish(topic: string, body: typeof sent[number]["body"]) { sent.push({ topic, body }); },
  } as unknown as Link;
  const preview: EyePreview = { busy: false };
  t.mock.method(performance, 'now', () => 3000);
  const canvas = { getContext: () => ({ putImageData() {} }), toDataURL: () => 'data:image/jpeg;base64,abcd' };
  Object.assign(globalThis, {
    document: { createElement: () => canvas, hidden: false },
    window: { setInterval(run: () => void) { tick = run; return 1; }, clearInterval() {} },
  });
  t.after(() => { Reflect.deleteProperty(globalThis, 'document'); Reflect.deleteProperty(globalThis, 'window'); });
  const stop = lampEye(link, { see: () => ({} as ImageData) }, () => true, preview);
  tick();
  assert.equal(sent[0].topic, 'sim/camera');
  receive({ source: 'webcam', id: sent[0].body.id });
  assert.equal(sent[1].topic, 'camera/jpeg');
  assert.equal(sent[1].body.frame_id, 'lamp');
  assert.equal(preview.frame?.src, 'data:image/jpeg;base64,' + sent[1].body.data);
  receive({ source: 'webcam', id: 'another tab' });
  assert.equal(preview.busy, true);
  assert.equal(preview.frame, undefined);
  tick();
  assert.equal(sent.length, 2);
  stop();
  assert.equal(sent.length, 2);
});
