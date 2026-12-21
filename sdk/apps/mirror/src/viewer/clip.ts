// The clip panel: after Record stops, or from Share once a test's run ends, it loops the clip over the
// room with trim handles and a title card, then Share…, Save or Discard. Nothing leaves this computer unless the person
// shares it. Ported from Mirror (physical-ai sdk/apps/mirror/src/clip.ts): here the page says what the clip is of
// (`about`) and where focus goes back to (`back`), in place of Mirror's own header.
import { compose, score, SIZES, type Card, type Format } from './clip-card';
import { cueAt, MIN_US, runSpan, trim, type Run, type Span } from './clip-pick';
import { copyRange, encoders, renderRange, type Snapshot } from './clip-render';

import './clip.css';

type Job = { key: string; controller: AbortController; promise: Promise<Blob>; blob?: Blob; progress: number };

const SITE = 'Physical AI OS';
const clock = (us: number) => {
  const s = Math.max(0, Math.round(us / 1e6));
  return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
};
const slug = (text: string) => text.normalize('NFKD').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40);

/** What a clip is of: the robot's name and the room. */
export type About = { name: string; room?: string };

export type SaveClip = (video: Blob, about: { room?: string; title?: string; seconds: number }) => Promise<{ page: string } | null>;

export function mountClip(about: () => About, opened: (open: boolean) => void = () => {}, back: () => HTMLElement | null = () => null,
  offers: (ready: boolean) => void = () => {}, save?: SaveClip) {
  const panel = document.createElement('dialog');
  panel.id = 'clip-panel';
  panel.setAttribute('aria-labelledby', 'clip-title');
  panel.innerHTML = `<div class="clip-body">
    <header><h2 id="clip-title">Clip</h2><span class="clip-pick"></span>
      <div class="clip-format" role="group" aria-label="Shape">
        <button type="button" data-format="wide" aria-pressed="true" title="Landscape, for X and YouTube">16:9</button>
        <button type="button" data-format="tall" aria-pressed="false" title="Vertical, for phones, Reels and TikTok">9:16</button>
      </div></header>
    <div class="clip-screen"><video playsinline disablepictureinpicture></video><canvas aria-hidden="true"></canvas></div>
    <div class="clip-trim">
      <div class="clip-track">
        <div class="clip-selection"></div><i class="clip-head"></i>
        <button type="button" class="clip-handle" data-edge="start" role="slider" aria-label="Clip start"></button>
        <button type="button" class="clip-handle" data-edge="end" role="slider" aria-label="Clip end"></button>
      </div>
      <span class="clip-length"></span>
    </div>
    <footer><button type="button" class="clip-discard">Discard</button><p class="clip-note" role="status" aria-live="polite"></p>
      <button type="button" class="clip-save">Save</button><button type="button" class="clip-share" autofocus>Share…</button></footer></div>`;
  document.body.append(panel);

  const $ = <T extends Element>(selector: string, root: ParentNode = panel) => root.querySelector<T>(selector)!;
  const video = $<HTMLVideoElement>('video');
  const screen = $<HTMLElement>('.clip-screen');
  const overlayCanvas = $<HTMLCanvasElement>('.clip-screen canvas');
  const overlay = overlayCanvas.getContext('2d')!;
  let format: Format = 'wide';
  function shape(next: Format) {
    format = next;
    screen.dataset.format = next;
    [overlayCanvas.width, overlayCanvas.height] = SIZES[next];
    for (const choice of panel.querySelectorAll<HTMLButtonElement>('button[data-format]')) {
      choice.setAttribute('aria-pressed', String(choice.dataset.format === next));
    }
  }
  shape('wide');
  for (const choice of panel.querySelectorAll<HTMLButtonElement>('button[data-format]')) {
    choice.onclick = () => {
      shape(choice.dataset.format as Format);
      note.textContent = '';
      // Paint the new shape at once, even while the preview is paused.
      if (snap) paint(overlay, card(), snap.span.start + video.currentTime * 1e6, video);
      soon();
    };
  }
  const track = $<HTMLElement>('.clip-track');
  const selection = $<HTMLElement>('.clip-selection');
  const head = $<HTMLElement>('.clip-head');
  const handles = { start: $<HTMLButtonElement>('[data-edge=start]'), end: $<HTMLButtonElement>('[data-edge=end]') };
  const lengthLabel = $<HTMLElement>('.clip-length');
  const pickLabel = $<HTMLElement>('.clip-pick');
  const note = $<HTMLElement>('.clip-note');
  const saveButton = $<HTMLButtonElement>('.clip-save');
  const discardButton = $<HTMLButtonElement>('.clip-discard');
  let kept = false;
  const shareButton = $<HTMLButtonElement>('.clip-share');

  let snap: Snapshot | undefined;
  let selected: Span = { start: 0, end: 0 };
  let run: Run | undefined;
  let previewURL = '', downloadURL = '';
  let job: Job | undefined;
  let waiting = false, dragging = false, later = 0;

  function card(): Card {
    const { name, room } = about();
    const covered = run && run.start < selected.end && (run.end ?? Infinity) > selected.start;
    // (a run is named on the card, never scored: the mirror's rooms are places to build, not tests)
    return covered ? { name, room, title: run!.title } : { name, room };
  }
  const length = () => (selected.end - selected.start) / 1e6;
  /** One picture of the clip at time `at`. The wide preview draws only the overlay above the video. */
  function paint(ctx: CanvasRenderingContext2D, c: Card, at: number, source?: CanvasImageSource, shapeOf = format) {
    const t = Math.max(selected.start, Math.min(at, selected.end));
    if (ctx === overlay) ctx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
    const picture = shapeOf === 'wide' && ctx === overlay ? undefined : source;
    const cue = cueAt(snap!.cues, t);
    compose(ctx, shapeOf, picture, c, (t - selected.start) / 1e6, length(), cue, cue ? (t - cue.t) / 1e6 : 0);
  }

  // The trim strip: where things happened, the selection and the playhead.
  const fraction = (t: number) => snap ? (t - snap.span.start) / (snap.span.end - snap.span.start) : 0;
  function layout() {
    if (!snap) return;
    const a = fraction(selected.start) * 100, b = fraction(selected.end) * 100;
    selection.style.left = a + '%';
    selection.style.width = (b - a) + '%';
    handles.start.style.left = a + '%';
    handles.end.style.left = b + '%';
    const total = snap.span.end - snap.span.start;
    for (const [edge, handle] of Object.entries(handles)) {
      const t = edge === 'start' ? selected.start : selected.end;
      handle.setAttribute('aria-valuemin', '0');
      handle.setAttribute('aria-valuemax', String(Math.round(total / 1e6)));
      handle.setAttribute('aria-valuenow', String(Math.round((t - snap.span.start) / 1e6)));
      handle.setAttribute('aria-valuetext', clock(t - snap.span.start));
    }
    lengthLabel.textContent = clock(selected.end - selected.start);
  }
  function seekToStart() {
    if (snap) video.currentTime = (selected.start - snap.span.start) / 1e6;
  }
  function frame(_now: number, meta: VideoFrameCallbackMetadata) {
    if (!snap || !panel.open) return;
    const at = snap.span.start + meta.mediaTime * 1e6;
    if (!dragging && (at >= selected.end - 20_000 || at < selected.start - 250_000)) seekToStart();
    paint(overlay, card(), at, video);
    head.style.left = fraction(at) * 100 + '%';
    video.requestVideoFrameCallback(frame);
  }
  video.addEventListener('ended', () => { seekToStart(); void video.play().catch(() => {}); });

  // A saved clip is rendered once per selection and reused by Share… and Save.
  const jobKey = () => selected.start + ':' + selected.end + ':' + format + ':' + JSON.stringify(card());
  function prepare() {
    const key = jobKey();
    if (job?.key === key) return job.promise;
    job?.controller.abort();
    const source = snap!, range = { ...selected }, c = card(), shapeOf = format;
    const controller = new AbortController();
    const current: Job = { key, controller, promise: Promise.resolve(new Blob()), progress: 0 };
    const render = (config: VideoEncoderConfig) => renderRange(source, range,
      (ctx, picture, t) => paint(ctx, c, range.start + t * 1e6, picture, shapeOf), done => {
      current.progress = done;
      if (waiting && job === current) note.textContent = 'Preparing your clip… ' + Math.round(done * 100) + '%';
    }, controller.signal, config);
    current.promise = (async () => {
      for (const config of encoders(source.fps, SIZES[shapeOf])) {
        if (controller.signal.aborted) break;
        if (!(await VideoEncoder.isConfigSupported(config).catch(() => undefined))?.supported) continue;
        const began = performance.now();
        try {
          const blob = await render(config);
          console.debug('Clip rendered', { encoder: config.hardwareAcceleration ?? 'any', ms: Math.round(performance.now() - began), seconds: (range.end - range.start) / 1e6 });
          return blob;
        } catch (error) {
          if (controller.signal.aborted) throw error;
          console.warn('Clip render failed with', config.hardwareAcceleration ?? 'any', 'encoder', error);
        }
      }
      throw new Error('No encoder rendered the clip');
    })().catch(error => {
      if (controller.signal.aborted) throw error;
      // Without a working decoder, keep the encoded samples as they are.
      console.warn('Clip render failed, saving without the title card', error);
      return copyRange(source, range);
    });
    current.promise.then(blob => { current.blob = blob; }, () => {});
    job = current;
    return current.promise;
  }
  function soon() {
    clearTimeout(later);
    later = window.setTimeout(() => { if (panel.open && !dragging) void prepare().catch(() => {}); }, 900);
  }

  function filename() {
    const c = card();
    return [slug(c.name) || 'robot', c.title ? slug(c.title) : 'clip', ...(format === 'tall' ? ['vertical'] : [])].join('-') + '.mp4';
  }
  function postText(link = location.href) {
    const c = card();
    return c.title
      ? `${c.name} · ${c.title} ${score(c)}, on ${SITE} ${link}`.replace(/ +,/, ',')
      : `${c.name}, on ${SITE} ${link}`;
  }
  function download(file: File) {
    if (downloadURL) URL.revokeObjectURL(downloadURL);
    const url = downloadURL = URL.createObjectURL(file);
    const a = document.createElement('a');
    a.href = url;
    a.download = file.name;
    a.click();
    window.setTimeout(() => { if (downloadURL === url) { URL.revokeObjectURL(url); downloadURL = ''; } }, 60_000);
  }
  async function ready(): Promise<File | undefined> {
    waiting = !job?.blob || job.key !== jobKey();
    saveButton.disabled = shareButton.disabled = true;
    if (waiting) note.textContent = 'Preparing your clip…';
    try {
      const blob = await prepare();
      return new File([blob], filename(), { type: 'video/mp4' });
    } catch (error) {
      if ((error as Error)?.name !== 'AbortError') note.textContent = 'Could not make the clip. Try again.';
      return undefined;
    } finally {
      saveButton.disabled = shareButton.disabled = false;
    }
  }
  // Popups and the share sheet need a recent click. A long render may outlast it.
  const activated = () => navigator.userActivation?.isActive ?? !waiting;

  saveButton.onclick = async () => {
    const file = await ready();
    if (!file) return;
    download(file);
    note.textContent = `Saved ${file.name} to your Downloads.`;
    done();
  };
  shareButton.onclick = async () => {
    const file = await ready();
    if (!file) return;
    const c = card();
    const shared = await save?.(job?.blob ?? file, { room: c.room, title: c.title, seconds: length() });
    const text = postText(shared ? new URL(shared.page, location.origin).href : undefined);
    if (navigator.canShare?.({ files: [file] })) {
      if (!activated()) { note.textContent = 'Your clip is ready. Press Share… again.'; return; }
      try {
        await navigator.share({ files: [file], text, title: card().title ?? card().name });
        note.textContent = 'Shared.';
        done();
        return;
      } catch (error) {
        if ((error as Error)?.name === 'AbortError') { note.textContent = ''; return; }
        if ((error as Error)?.name === 'NotAllowedError') { note.textContent = 'Your clip is ready. Press Share… again.'; return; }
      }
    }
    // No file sharing here: save the video and open a ready post to attach it to.
    download(file);
    const post = new URL('https://x.com/intent/post');
    post.searchParams.set('text', text);
    note.textContent = `Saved ${file.name}. Attach the video you just saved to your post. `;
    const link = document.createElement('a');
    link.href = post.href;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = 'Open the post on X';
    note.append(link);
    if (activated()) window.open(post, '_blank', 'noopener,noreferrer');
    done();
  };

  // Trim handles: drag, or arrows (Shift for 2 s), Home and End.
  function move(edge: 'start' | 'end', to: number) {
    if (!snap) return;
    selected = trim(snap.span, selected, edge, to);
    layout();
    note.textContent = '';
    soon();
  }
  for (const [edge, handle] of Object.entries(handles) as ['start' | 'end', HTMLButtonElement][]) {
    let grabbed = 0;      // (how far from its middle it was taken: its press is 44 wide, so the bar keeps under the finger)
    handle.onpointerdown = event => {
      handle.setPointerCapture(event.pointerId);
      const box = handle.getBoundingClientRect();
      grabbed = event.clientX - (box.left + box.width / 2);
      dragging = true;
      video.pause();
    };
    handle.onpointermove = event => {
      if (!dragging || !snap || !handle.hasPointerCapture(event.pointerId)) return;
      const box = track.getBoundingClientRect();
      const f = Math.max(0, Math.min(1, (event.clientX - grabbed - box.left) / box.width));
      move(edge, snap.span.start + f * (snap.span.end - snap.span.start));
      // Scrub to the edge being moved so the person sees where it lands.
      video.currentTime = ((edge === 'start' ? selected.start : selected.end - 100_000) - snap.span.start) / 1e6;
    };
    handle.onpointerup = handle.onpointercancel = () => {
      if (!dragging) return;
      dragging = false;
      seekToStart();
      void video.play().catch(() => {});
    };
    handle.onkeydown = event => {
      const step = event.shiftKey ? 2e6 : 5e5;
      const at = edge === 'start' ? selected.start : selected.end;
      const to = { ArrowLeft: at - step, ArrowDown: at - step, ArrowRight: at + step, ArrowUp: at + step,
        Home: -Infinity, End: Infinity }[event.key];
      if (to === undefined) return;
      event.preventDefault();
      move(edge, to);
      seekToStart();
    };
  }

  /** Open the panel on `range` of `next`, playing at once. */
  function show(next: Snapshot, range: Span, chosen?: Run) {
    job?.controller.abort();
    job = undefined;
    snap = next;
    selected = { ...range };
    run = chosen;
    pickLabel.textContent = run ? run.title + (score(card()) ? ' · ' + score(card()) : '') : '';
    note.textContent = '';
    kept = false;
    discardButton.textContent = 'Discard';
    if (previewURL) URL.revokeObjectURL(previewURL);
    previewURL = URL.createObjectURL(copyRange(next));
    video.src = previewURL;
    if (!panel.open) { panel.showModal(); opened(true); }
    layout();
    seekToStart();
    video.requestVideoFrameCallback(frame);
    // Autoplay with sound can be refused: fall back to a muted loop.
    void video.play().catch(() => { video.muted = true; return video.play(); }).catch(() => {});
    soon();
  }
  panel.addEventListener('close', () => {
    opened(false);
    clearTimeout(later);
    job?.controller.abort();
    job = undefined;
    video.pause();
    video.removeAttribute('src');
    video.load();
    if (previewURL) URL.revokeObjectURL(previewURL);
    previewURL = '';
    if (!kept && offered && snap === offered.snap) dropOffer();
    snap = undefined;
    run = undefined;
    back()?.focus({ preventScroll: true });
  });
  // Once saved or shared, Discard becomes Done. Esc or Discard drops the clip;
  // a stray click on the room does nothing.
  function done() {
    kept = true;
    discardButton.textContent = 'Done';
  }
  discardButton.onclick = () => panel.close();

  // A moment's run, captured while it played, waits on Share once it ends (no note over the room: the owner, 18 Dec). Its
  // pictures are kept for a few minutes, or until the next run replaces them.
  let offered: { snap: Snapshot; run: Run } | undefined, keepTimer = 0;
  function dropOffer() {
    clearTimeout(keepTimer);
    offered = undefined;
    offers(false);
  }
  function openOffer() {
    if (!offered) return false;
    const { snap: taken, run: chosen } = offered;
    // (a run shorter than the encoder took to start, as at 20×, leaves nothing of its own span: the whole recording then)
    const span = runSpan(taken.span, chosen);
    show(taken, span.end - span.start >= MIN_US ? span : taken.span, chosen);
    return true;
  }
  /** A run to clip, opened by Share, which is lit while it waits (#162). */
  function offer(taken: Snapshot, chosen: Run) {
    offered = { snap: taken, run: chosen };
    clearTimeout(keepTimer);
    keepTimer = window.setTimeout(dropOffer, 5 * 60_000);
    offers(true);
  }
  /** Takes the panel and the offer off the page. */
  function remove() {
    if (panel.open) panel.close();
    dropOffer();
    panel.remove();
  }
  return { show, offer, openOffer, remove };
}
