// The lamp's eye in a simulated room: what its camera would see, drawn from the middle of its shade in the 3D room
// (Stage.see), sent to the person's sim as its camera (camera/jpeg, frame_id "lamp"), so `pai look`, the MCP look tool,
// a program and the See pane all see the room as the lamp faces it. Without it the sim shows its test card.
//
// The sim takes one page's frames at a time: the page asks for the camera (sim/camera {on, id}), the sim says whose
// it is (sim/camera/source), and a camera silent for 3 s is the test card again (pai sim_senses.Camera). Mirror's
// webcam did the same (sdk/apps/mirror cameraSource.ts, browser.ts). 640 by 480, as a lamp's own camera gives at least
// (at 320 the agent said the picture was too small to make out a mug), two and a half a second; none while the page is
// hidden, when the camera is let go.
//
// Steady on a slow computer (the lead's test card, 18 December: a browser drawing without a GPU): the camera is asked for
// again every second while it is ours, so a slow frame never loses it to the sim's 3 s; a frame slower than SLOW is taken
// at 320 by 240 from then on; and one frame is drawn before the camera is asked for, so the slowest, first drawing (the
// room's shaders made for the eye) is over before the sim waits for a frame.

import type { Link } from '../link';

export const EYE_WIDE = 640;
export const EYE_HIGH = 480;
export const EYE_EVERY_MS = 400;
const QUALITY = 0.7;
const SMALL_WIDE = 320, SMALL_HIGH = 240;
const SLOW = 350;                                      // ms for a frame, drawn and made a JPEG: slower, the small size
const KEEP_EVERY = 1000;                               // ms between the camera asked for again while it is ours

type Sees = { see(wide: number, high: number): ImageData | null; seeInto?(wide: number, high: number, into: Uint8Array): Promise<boolean> };

// (off the page's thread where the browser can: the GPU read back later and the JPEG made in a worker, eye-jpeg.worker.ts;
// the performance pass, 18 December: on a slow computer the eye held the page 13% of the time, in pieces of 20 to 50 ms)
/** How long a JPEG may take in the worker before the eye goes back to making them on the page. */
const WORKER_MS = 3000;

function jpegWorker(): Worker | null {
  if (typeof Worker === 'undefined' || typeof OffscreenCanvas === 'undefined') return null;
  try { return new Worker(new URL('./eye-jpeg.worker.ts', import.meta.url), { type: 'module' }); } catch { return null; }
}

// Local DJ practice can show the JPEG it publishes without subscribing to
// its own large messages on the same socket as guest lines and music cues.
export type EyePreview = { busy: boolean; frame?: { src: string; at: number } };

/** Sends the lamp's view to the sim on `link` while the page shows; returns the way to stop (and let the camera go). */
export function lampEye(link: Link, stage: Sees, inRoom: () => boolean, preview?: EyePreview): () => void {
  const canvas = document.createElement('canvas');
  let wide = EYE_WIDE, high = EYE_HIGH;
  canvas.width = wide;
  canvas.height = high;
  const context = canvas.getContext('2d');
  let id = '', ours = false, others = false, asked = preview ? -Infinity : 0, kept = 0, stopped = false, ready = false;
  const small = () => { wide = SMALL_WIDE; high = SMALL_HIGH; canvas.width = wide; canvas.height = high; };
  let worker = stage.seeInto ? jpegWorker() : null, busy = false, spare: Uint8Array | null = null, asked2 = 0;
  const waiting = new Map<number, (data: string | null, pixels: ArrayBuffer) => void>();
  // (a worker that fails, to load or to make a JPEG, or that does not answer within WORKER_MS: the old way from now on,
  // never an eye gone dark; what waits on it is answered with nothing, and the next frame is made on the page)
  const giveUp = () => {
    worker?.terminate();
    worker = null;
    for (const answer of waiting.values()) answer(null, new ArrayBuffer(0));
    waiting.clear();
  };
  if (worker) {
    worker.onmessage = (event: MessageEvent<{ id: number; data?: string; error?: string; pixels: ArrayBuffer }>) => {
      const answer = waiting.get(event.data.id);
      waiting.delete(event.data.id);
      answer?.(event.data.data ?? null, event.data.pixels);
      if (event.data.error || !event.data.data) giveUp();
    };
    worker.onerror = giveUp;
    worker.onmessageerror = giveUp;
  }
  const jpeg = (pixels: Uint8Array, w: number, h: number) => new Promise<{ data: string | null; pixels: ArrayBuffer }>((done) => {
    if (!worker) { done({ data: null, pixels: new ArrayBuffer(0) }); return; }
    const id = ++asked2;
    const late = window.setTimeout(giveUp, WORKER_MS);
    waiting.set(id, (data, back) => { window.clearTimeout(late); done({ data, pixels: back }); });
    worker.postMessage({ id, pixels: pixels.buffer, wide: w, high: h, quality: QUALITY }, [pixels.buffer]);
  });
  const publish = (data: string) => {
    if (stopped || !inRoom()) return;
    const now = Date.now();
    try {
      link.publish('camera/jpeg', { timestamp: { sec: Math.floor(now / 1000), nsec: (now % 1000) * 1e6 }, frame_id: 'lamp',
        data, format: 'jpeg' });
      if (preview) preview.frame = { src: 'data:image/jpeg;base64,' + data, at: performance.now() };
    } catch { ours = false; }                           // (the bridge stopped taking messages: asked again in two seconds)
  };
  // (one frame at a time: the next waits for this one, so a slow computer sends fewer, never a queue of them)
  const offThread = async (began: number) => {
    busy = true;
    try {
      const w = wide, h = high;
      const pixels = spare && spare.length === w * h * 4 ? spare : new Uint8Array(w * h * 4);
      spare = null;
      const read = stage.seeInto!(w, h, pixels);
      performance.clearMeasures('pg:eye-main');           // (what of it held the page: the drawing; the rest is the GPU's and the worker's)
      performance.measure('pg:eye-main', { start: began });
      if (!(await read)) { giveUp(); return; }           // (the old way from now on)
      const made = await jpeg(pixels, w, h);
      spare = made.pixels.byteLength ? new Uint8Array(made.pixels) : null;
      if (stopped || !ours || !made.data) return;
      performance.clearMeasures('pg:eye');
      performance.measure('pg:eye', { start: began });
      if (wide > SMALL_WIDE && performance.now() - began > SLOW) small();
      publish(made.data);
    } catch { giveUp(); } finally { busy = false; }
  };

  const ask = () => {
    if (link.state.phase !== 'open') return;
    id = crypto.randomUUID();
    asked = kept = performance.now();
    // (a bridge that takes no messages, or one before its hello, says so by throwing: the camera is asked for again later)
    try { link.publish('sim/camera', { on: true, id }); } catch { id = ''; }
  };
  const letGo = () => {
    if (!ours && !id) return;
    ours = false;
    id = '';
    if (link.state.phase === 'open') {
      try { link.publish('sim/camera', { on: false }); } catch { /* the sim lets a closed page's camera go itself */ }
    }
  };
  const listening = link.subscribe('sim/camera/source', (message) => {
    const now = message as { source?: string; id?: string };
    const was = ours;
    ours = now?.source === 'webcam' && !!id && now.id === id;
    others = now?.source === 'webcam' && !ours;          // (another page of this sim has it: a second tab, or Mirror)
    if (others) id = ''; // Closing this tab must not release the new owner’s camera.
    if (preview) { preview.busy = others; if (!ours) preview.frame = undefined; }
    if (ours && !was) send();                           // (the camera given: the room at once, not at the next tick: #170)
  });

  const timer = window.setInterval(() => {
    if (stopped || !context) return;
    if (document.hidden || !inRoom()) { letGo(); return; }
    if (!ready) {                                       // (one frame first, unsent: the slowest is over before the sim waits;
      const began = performance.now();                  // drawn as soon as the room is, while the link still opens: #170)
      if (!stage.see(wide, high)) return;
      if (performance.now() - began > SLOW * 4) small();  // (the first is the slowest: its shaders are made then)
      ready = true;
      if (link.state.phase !== 'open') return;          // (else on: the camera asked for in this same tick)
    }
    if (link.state.phase !== 'open') return;
    // (asked again when no page has the camera, and not in the last two seconds: never taken from another page, or two
    // tabs would take it from each other for ever; when that page lets go, or goes, the camera is free and asked for)
    if (!ours && !others && performance.now() - asked > 2000) ask();
    if (ours && performance.now() - kept > KEEP_EVERY) {   // (kept ours while a frame is slow: the same id, the sim's 3 s again)
      kept = performance.now();
      try { link.publish('sim/camera', { on: true, id }); } catch { /* asked for again when the sim lets it go */ }
    }
    send();
  }, EYE_EVERY_MS);

  /** One frame of the room, as the lamp sees it, to the sim: only while the camera is this page's. */
  function send() {
    if (stopped || !context || !ours || !ready || document.hidden) return;
    const began = performance.now();
    if (worker) { if (!busy) void offThread(began); return; }
    const image = stage.see(wide, high);
    if (!image) return;
    context.putImageData(image, 0, 0);
    // (made at once, not with toBlob: on a busy page toBlob's answer waits behind the room's own drawing, 3 s and more in a
    // browser with no GPU, longer than the sim waits for a frame; toDataURL takes some milliseconds, and is base64 already)
    const data = canvas.toDataURL('image/jpeg', QUALITY).split(',', 2)[1];
    for (const name of ['pg:eye', 'pg:eye-main']) {  // (a frame's cost, drawn and made a JPEG, all of it on the page's thread here,
      performance.clearMeasures(name);                  // for the performance checks: the latest only, as a PerformanceObserver
      performance.measure(name, { start: began });      // sees each one)
    }
    if (wide > SMALL_WIDE && performance.now() - began > SLOW) small();
    if (!data) return;
    publish(data);
  }

  return () => {
    stopped = true;
    window.clearInterval(timer);
    worker?.terminate();
    listening();
    letGo();
  };
}
