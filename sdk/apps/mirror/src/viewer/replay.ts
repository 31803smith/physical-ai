// Record a clip of the room. Nothing is captured until the person presses
// Record or a moment's run plays. Ported from Mirror (physical-ai sdk/apps/mirror/src/replay.ts): here the page
// draws its own Record button from the state this tells (`told`), and there is no camera picture in the corner. Pictures come from the just-rendered GPU
// frame, never from a screen capture, and stay in memory until the clip panel
// saves or shares them, or the person discards them.
import { watchActions } from './actions';
import { FPS, ReplayClock } from '../replay-clock';
import { Mix, RATE, ReplayBuffer } from '../replay-buffer';
import { setReplaySink, type Source } from '../replay-audio';
import { HEIGHT, WIDTH } from './clip-card';
import { actionSpan, type Acted, type Cue, type Run, type Span } from './clip-pick';
import type { Snapshot } from './clip-render';
import { checklist, score, type Rule, type Status } from '../moment-text';
import type { Link } from '../link';

// Level 3.1 carries 720p at 30 fps, level 4.0 at 60.
const VIDEO = (fps: number): VideoEncoderConfig => ({
  codec: fps > FPS ? 'avc1.420028' : 'avc1.42001f', width: WIDTH, height: HEIGHT,
  bitrate: fps > FPS ? 4_000_000 : 2_500_000, framerate: fps, latencyMode: 'realtime', avc: { format: 'avc' },
});
const AUDIO: AudioEncoderConfig = {codec:'mp4a.40.2',sampleRate:RATE,numberOfChannels:1,bitrate:96000};
const now = () => Math.round(performance.now()*1000);
export const RECORD_US = 60_000_000;
// A Record lasts a minute from when the robot first acts (an agent may think for longer before its program moves the
// lamp: #61), and stops by itself after this long if nothing happens at all.
const IDLE_US = 5 * 60_000_000;
// A run of the room's tests is recorded from Let's go to its result (runshow/), however long it takes, up to this.
const RUN_US = 15 * 60_000_000;
// Its clip opens on the last of it: the final tests and the result (the recording keeps a little more: replay-buffer.ts).
const RUN_CLIP_US = 60_000_000;
// How far a joint must go from where it last stood to count as moving: a robot standing still says the same pose.
const MOVED = 0.01;
// Keep capturing briefly after a moment ends, so its clip holds the reaction.
const TAIL_US = 1_500_000;
type Stage = { scene?: string; moment?: string | null; run?: number; playing?: boolean; elapsed_s?: number; speed?: number;
  duration_s?: number; goals?: { say: string; status: Status }[] };
type Moment = { name: string; title?: string; lasts?: number; goals?: Rule[] };

export type Devices = Record<'camera' | Source,boolean>;
/** Where finished captures go: the panel for a Record, the offer for a moment's run. */
export type Clips = {
  show(snap: Snapshot, range: Span, run?: Run): void;
  offer(snap: Snapshot, run: Run): void;
};

/** What the page's Record button shows: whether recording can start, and for how long it has been going. */
export type RecordState = { ready: boolean; recording: boolean; seconds: number; why: string };

/** Base64 of 16-bit little-endian samples, `channels` interleaved, as the first channel's samples from -1 to 1. */
export function pcmOf(base64: string, channels: number): Float32Array | undefined {
  let bytes;
  try { bytes = atob(base64); } catch { return undefined; }
  const samples = new Float32Array(Math.floor(bytes.length / (2*channels)));
  for (let i=0;i<samples.length;i++) {
    const j = i*2*channels;
    samples[i] = ((bytes.charCodeAt(j+1)<<24 | bytes.charCodeAt(j)<<16)>>16)/32768;
  }
  return samples;
}

export function makeReplay(link: Link, told: (state: RecordState) => void) {
  let stage: HTMLCanvasElement | undefined;          // (the room's canvas, as its frames are drawn: frame)
  // (the person's own camera and mic are not lent here; the speaker lane carries the robot's voice: sound)
  const devices: Devices = { camera: false, mic: false, speaker: true };
  const changed = () => {};
  const movie = document.createElement('canvas');
  movie.width = WIDTH;
  movie.height = HEIGHT;
  const ctx = movie.getContext('2d', {alpha:false})!;
  const ring = new ReplayBuffer<EncodedVideoChunk, EncodedAudioChunk>();
  let video: VideoEncoder | undefined, audio: AudioEncoder | undefined;
  let videoMeta: EncodedVideoChunkMetadata | undefined, audioMeta: EncodedAudioChunkMetadata | undefined;
  let timer = 0, epoch = 0, pace = new ReplayClock(), key = -Infinity, origin = 0;
  let cues: Cue[] = [];
  let ready = false, aac = false, sixty = false, failed = '';
  // The room's smoothed draw interval, measured even while nothing records.
  let lastDraw = 0, drawEvery = 0, warmed = false, fps = FPS;
  let syncSources: (() => void) | undefined;
  const stops: (()=>void)[] = [];
  let clips: Clips | undefined;
  // Why the encoder runs: a Record from `recording`, and/or a moment's run.
  let recording: number | undefined, ticking = 0, autoStop = 0;
  // (a run's Record: kept going until the show says so, and opened on its end, not trimmed to what the robot did)
  let wholeRun = false;
  // What the page paints over each recorded picture (the show's cards: runshow/paint.ts), if anything.
  let overlay: ((ctx: CanvasRenderingContext2D, wide: number, high: number) => void) | undefined;
  // What happened during a Record (#61), and what tells it.
  let acted: Acted | undefined;
  // (the lamp's light still showing something of its own when Record stops: a pulse or a beat is one message and then
  // animates on the page, so the clip runs on to Stop instead of ending at the lamp's words, #139)
  let lit = false;
  const watching: (() => void)[] = [];
  let current: Run | undefined, tail = 0;
  const moments = new Map<string, Moment>();

  function label() {
    const available = ready && link.state.phase === 'open';
    // (the minute counts from when the robot first acts, as it stops a minute after: 0:00 while it has not yet)
    const seconds = recording === undefined || !acted ? 0 : Math.floor((now() - acted.first) / 1e6);
    // (a run's own recording, Let's go's, is not shown as the person's Record: the bar stays at Record through a run, #162)
    const mine = recording !== undefined && !wholeRun;
    told({ ready: available || recording !== undefined, recording: mine, seconds: mine ? seconds : 0,
      why: failed || (!ready ? 'Recording needs WebCodecs and H.264 on localhost or HTTPS'
        : available ? 'Record a clip of what your robot does, up to a minute of it' : 'Recording starts once the robot is connected') });
  }
  const capturing = () => recording !== undefined || (current !== undefined && current.end === undefined) || !!tail;

  /** Stop the encoders and forget every sample. */
  function stop() {
    ++epoch;
    syncSources = undefined;
    setReplaySink();
    for (const release of stops.splice(0)) release();
    clearInterval(timer);
    if (video?.state === 'configured') video.close();
    if (audio?.state === 'configured') audio.close();
    video = audio = videoMeta = audioMeta = undefined;
    ring.clear();
    cues = [];
    pace = new ReplayClock();
    key = -Infinity;
    queueMicrotask(changed);
  }

  function sound(ticket: number) {
    const mix = new Mix();
    const clock = () => Math.max(0,Math.round((now()-origin)*RATE/1e6));
    const feed = (source:Source, samples:Float32Array, rate:number) => {
      if (ticket === epoch && devices[source]) mix.append(source,samples,rate,clock());
    };
    setReplaySink(feed);
    function read(source:Source,topic:string) {
      return link.subscribe(topic, msg => {
        const {audio: header,pcm_b64} = (msg ?? {}) as {audio?:{channels:number;sample_rate:number;sample_format:string};pcm_b64?:string};
        if (header?.sample_format !== 'S16LE' || !pcm_b64 || !(header.channels>=1 && header.channels<=8)) return;
        const samples = pcmOf(pcm_b64, header.channels);
        if (samples) feed(source,samples,header.sample_rate);
      });
    }
    // Advertisements may arrive after serverInfo. Follow one declared stream
    // per input, and the person's device choices, without restarting the movie.
    if (link.info?.name !== 'simulated lamp-bridge') {
      const inputs = new Map<Source,{topic:string; release:()=>void}>();
      const follow = (source: Source, topic?: string) => {
        const current = inputs.get(source);
        const wanted = devices[source] ? topic : undefined;
        if (current?.topic === wanted) return;
        current?.release();
        inputs.delete(source);
        if (wanted) inputs.set(source,{topic:wanted,release:read(source,wanted)});
      };
      syncSources = () => {
        const topics = [...link.channels.values()].filter(c => c.schemaName?.endsWith('/Audio'))
          .map(c => c.topic).sort();
        follow('mic',topics.find(t => /(^|\/)mic(rophone)?\d*\/audio$/.test(t)));
        follow('speaker',topics.find(t => /(^|\/)speaker\d*\/play$/.test(t)));
      };
      syncSources();
      stops.push(() => { for (const input of inputs.values()) input.release(); });
    } else {
      // The simulated robot sends no sound of its own. With a voice (its sim/speech service, there when the sim has
      // a relay key), each line it says is spoken into the clip as it is said: a little after its caption, by the
      // time the voice takes to make.
      const speaks = () => [...link.services.values()].some(service => service.name === 'sim/speech');
      stops.push(link.subscribe('voice/said', msg => {
        const {text, finished} = (msg ?? {}) as {text?: unknown; finished?: unknown};
        if (finished !== true || typeof text !== 'string' || !text.trim() || !speaks()) return;
        void link.call('sim/speech', {text: text.trim()}).then(reply => {
          const {pcm, rate} = (reply ?? {}) as {pcm?: unknown; rate?: unknown};
          const samples = typeof pcm === 'string' ? pcmOf(pcm, 1) : undefined;
          if (samples && typeof rate === 'number') feed('speaker', samples, rate);
        }).catch(() => { /* no voice for this line: the clip goes on without it */ });
      }));
    }
    audio = new AudioEncoder({
      output(chunk,meta) {
        if (ticket !== epoch) return;
        if (meta?.decoderConfig) audioMeta = meta;
        ring.pushAudio(chunk);
      },
      // Keep the pictures: the clip goes on without sound.
      error() { if (ticket === epoch) { aac = false; clearInterval(timer); setReplaySink(); audio = audioMeta = undefined; } },
    });
    audio.configure(AUDIO);
    const drain = () => {
      if (ticket !== epoch || !audio || audio.state !== 'configured') return;
      const end = clock();
      // Drain a delayed timer in small batches. Never send an unbounded burst to
      // the AAC encoder; after a very long stall, skip the silence it missed.
      if (end - mix.cursor > RATE * 30) mix.cursor = end - 1024;
      let budget = 6 - audio.encodeQueueSize;
      while (budget-- > 0 && mix.cursor + 1024 <= end) {
        const timestamp = origin + Math.round(1e6*mix.cursor/RATE);
        const block = new AudioData({format:'f32',sampleRate:RATE,numberOfFrames:1024,numberOfChannels:1,
          timestamp,data:mix.take(1024)});
        try { audio.encode(block); } finally { block.close(); }
      }
    };
    audio.ondequeue = drain;
    timer = window.setInterval(drain,40);
  }

  /** Start the encoders if they are not running yet. */
  function begin() {
    if (video || !ready || link.state.phase !== 'open' || document.hidden) return !!video;
    stop();
    failed = '';
    const ticket = epoch;
    origin = now();
    video = new VideoEncoder({
      output(chunk,meta) {
        if (ticket !== epoch) return;
        if (meta?.decoderConfig) videoMeta = meta;
        ring.pushVideo(chunk);
      },
      error(error) {
        if (ticket !== epoch) return;
        failed = 'Recording stopped: ' + error.message;
        recording = undefined; current = undefined; tail = 0; acted = undefined;
        unwatch();
        stop();
        label();
      },
    });
    // 60 fps where the room itself runs at its best at 60 Hz (Apple silicon), else 30.
    fps = sixty && stage?.dataset.quality === 'high' && drawEvery > 0 && drawEvery < 18_200 ? 60 : FPS;
    pace = new ReplayClock(fps);
    video.configure(VIDEO(fps));
    if (aac) sound(ticket);
    for (const [topic,who] of [['voice/said','robot'],['voice/heard','person']] as const) {
      stops.push(link.subscribe(topic, msg => {
        const text = (msg as {text?:string})?.text;
        if (typeof text === 'string' && text.trim()) cues.push({t:now(),text:text.trim(),who});
      }));
    }
    // (and what the lamp does that has no body in the room, "📱 Lamp sent the photo to Mia": actions.ts, as the room shows it)
    stops.push(watchActions(link, action => cues.push({t:now(),text:`${action.icon} ${action.line}`,who:'action'})));
    queueMicrotask(changed);
    return true;
  }

  /** Wait for the last pictures, freeze them, and stop if nothing else needs the encoder. */
  async function finish(): Promise<Snapshot | undefined> {
    const ticket = epoch;
    await Promise.all([video?.flush(), audio?.flush()].map(p => p?.catch(() => {})));
    if (ticket !== epoch) return;
    const snap = snapshot();
    if (!capturing()) stop();
    return snap;
  }
  function snapshot(): Snapshot | undefined {
    ring.expire(now());
    if (!ring.video.length || !videoMeta) return;
    const first = ring.video[0].timestamp;
    const last = ring.video.at(-1)!;
    return {
      video: ring.video.slice(), audio: ring.audio.filter(c => c.timestamp >= first), videoMeta, audioMeta,
      span: {start:first,end:last.timestamp+(last.duration ?? 0)}, cues: cues.slice(), fps,
    };
  }

  /** Notes the robot acting during a Record, for `lasting` µs (a line takes as long as it is said): the first time
      starts the minute it is recorded for. */
  function act(lasting = 0) {
    if (recording === undefined) return;
    if (wholeRun) { const t = now(); acted = acted ? { first: acted.first, last: Math.max(acted.last, t + lasting) } : { first: t, last: t }; return; }
    const t = now();
    if (!acted) {
      acted = { first: t, last: t };
      clearTimeout(autoStop);
      autoStop = window.setTimeout(() => void end(), RECORD_US/1000);
    }
    acted.last = Math.max(acted.last, t + lasting);
  }
  /** Listens, for a Record, for the robot moving, its light changing and anyone speaking: a person's words heard
      (voice/heard, as a guest's in a test) start the minute too, since what the robot does next is the clip. */
  function watch() {
    let pose: number[] | undefined;
    const lights = new Map<string, string>();
    watching.push(link.subscribe('body/joint_states', msg => {
      const now = (msg as {position?: unknown})?.position;
      if (!Array.isArray(now) || !now.every(n => typeof n === 'number')) return;
      if (pose && now.some((n, i) => Math.abs(n - (pose![i] ?? n)) > MOVED)) act(); else if (pose) return;
      pose = now.slice();
    }));
    for (const topic of ['light/state', 'light/drawn']) watching.push(link.subscribe(topic, msg => {
      const { on, colour, level, effect } = (msg ?? {}) as Record<string, unknown>;
      const said = JSON.stringify([on, colour, level, effect ?? null]), before = lights.get(topic);
      lights.set(topic, said);
      // (a room rests its ring warm at level 1 or 2, or off: anything else is the lamp's own light, a pulse or a colour)
      if (topic === 'light/drawn') lit = on !== false && (Boolean(effect) || (colour !== undefined && colour !== 'warm') || Number(level) >= 3);
      if (before !== undefined && before !== said) act();
    }));
    for (const topic of ['voice/said', 'voice/heard']) watching.push(link.subscribe(topic, msg => {
      const text = (msg as {text?: unknown})?.text;
      // (about 2.6 words a second, or six characters a second in a language written without spaces)
      if (typeof text === 'string' && text.trim()) act(saying(text) * 1e6);
    }));
  }
  const saying = (text: string) => {
    const dense = (text.match(/[\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]/g) ?? []).length;
    return Math.max(1, text.split(/\s+/).filter(Boolean).length / 2.6 + dense / 6);
  };
  function unwatch() { for (const release of watching.splice(0)) release(); }

  function record() {
    // (pressed while a run records: the recording becomes theirs, shown, and their Stop opens it; the run's end leaves it be)
    if (recording !== undefined && wholeRun) { wholeRun = false; clearTimeout(autoStop); autoStop = window.setTimeout(() => void end(), IDLE_US/1000); label(); return; }
    if (recording !== undefined) { void end(); return; }
    start(false);
  }
  /** A recording of a run of the room's tests (runshow/), not shown as a Record: it goes on until `endRun` (or RUN_US),
      and its clip, the run's last minute with the result, waits on Share. False when recording cannot start, or a Record is going already. */
  function recordRun() {
    if (recording !== undefined) return false;
    return start(true);
  }
  function endRun() { if (recording !== undefined && wholeRun) void end(); }
  function start(run: boolean) {
    if (!begin()) { label(); return false; }
    recording = now();
    acted = undefined;
    lit = false;
    wholeRun = run;
    watch();
    clearInterval(ticking);
    ticking = window.setInterval(label,250);
    autoStop = window.setTimeout(() => void end(), (run ? RUN_US : IDLE_US)/1000);
    label();
    return true;
  }
  async function end() {
    if (recording === undefined) return;
    const stillLit = lit && acted !== undefined;
    const from = recording, happened = stillLit ? { first: acted!.first, last: now() } : acted, run = wholeRun;
    lit = false;
    recording = undefined;
    wholeRun = false;
    acted = undefined;
    unwatch();
    clearInterval(ticking);
    clearTimeout(autoStop);
    label();
    const until = now();
    const snap = await finish();
    if (!snap) {
      failed = 'Nothing was recorded: the room had not drawn yet. Try again.';
      label();
      return;
    }
    // The last picture holds until Stop, as it did on screen.
    snap.span.end = Math.max(snap.span.end, until);
    // (the clip opens trimmed to what the robot did; its handles still reach the whole recording)
    const span = {start: Math.max(snap.span.start,from), end: snap.span.end};
    // (a run's clip is offered, as a moment's run is: Share opens it on the run's last minute; the panel never
    // opens over the run's results and its failed test's card by itself, #162)
    if (run) clips?.offer(snap, {id: 'lets-go', title: "Let's go", start: Math.max(span.start, span.end - RUN_CLIP_US), end: span.end, met: 0, total: 0});
    else clips?.show(snap, actionSpan(span, happened));
  }

  // Moment runs come from the simulator's stage, whichever page or CLI starts them.
  const offs: (() => void)[] = [];
  offs.push(link.subscribe('sim/scene', msg => {
    const scene = msg as {name?: string; moments?: Moment[]};
    if (!Array.isArray(scene?.moments)) return;
    moments.clear();
    for (const m of scene.moments) if (m?.name) moments.set(`${scene.name}/${m.name}`, m);
  }));
  offs.push(link.subscribe('sim/stage', msg => follow(msg as Stage)));
  function goals(run: Run, stage: Stage) {
    if (!Array.isArray(stage.goals)) return;
    const moment = moments.get(`${stage.scene}/${stage.moment}`);
    if (Array.isArray(moment?.goals)) {
      // The card, toast, video and share text all score the same visible goals.
      const result = score(checklist(moment.goals, stage.goals, moment.lasts ?? stage.duration_s ?? 0));
      run.total = result.total;
      run.met = result.met;
      return;
    }
    // Older simulators may supply only the stage results.
    run.total = stage.goals.length;
    run.met = stage.goals.filter(g => g?.status === 'met').length;
  }
  function follow(stage: Stage) {
    if (!stage || typeof stage !== 'object') return;
    const t = now();
    const id = stage.moment ? [stage.scene,stage.moment,stage.run].join('/') : '';
    if (current?.id === id) goals(current, stage);
    if (current && current.end === undefined && (current.id !== id || !stage.playing)) {
      const run = current;
      run.end = t;
      clearTimeout(tail);
      tail = window.setTimeout(async () => {
        tail = 0;
        const snap = await finish();
        if (snap && run.end! > snap.span.start) clips?.offer(snap, run);
      }, TAIL_US/1000);
    }
    if (id && stage.playing && current?.id !== id) {
      const elapsed = Math.max(0,Number(stage.elapsed_s) || 0) / Math.max(.25,Number(stage.speed) || 1);
      const moment = stage.moment!;
      current = {id, title: moments.get(`${stage.scene}/${moment}`)?.title ?? moment.replace(/[-_]/g,' ').replace(/^./,c => c.toUpperCase()),
        start: t - Math.round(elapsed*1e6), met: 0, total: 0};
      goals(current, stage);
      begin();
    }
  }

  function frame(canvas:HTMLCanvasElement) {
    stage = canvas;
    const time = now();
    const gap = time - lastDraw;
    lastDraw = time;
    if (gap > 0 && gap < 250_000) drawEvery = drawEvery ? drawEvery * .9 + gap * .1 : gap;
    if (video?.state !== 'configured' || !canvas.width || !canvas.height) return;
    const timing = pace.next(time,video.encodeQueueSize);
    if (!timing) return;
    const scale = Math.max(WIDTH/canvas.width,HEIGHT/canvas.height);
    const w = canvas.width*scale, h = canvas.height*scale;
    ctx.drawImage(canvas,(WIDTH-w)/2,(HEIGHT-h)/2,w,h);
    if (overlay) { ctx.save(); try { overlay(ctx, WIDTH, HEIGHT); } catch { /* the picture goes on without it */ } ctx.restore(); }
    const still = new VideoFrame(movie,timing);
    const keyFrame = timing.timestamp-key>=1e6;
    try { video.encode(still,{keyFrame}); } finally { still.close(); }
    if (keyFrame) key = timing.timestamp;
  }

  /** The connection or the page changed: a Record ends and opens its panel, a run is dropped. */
  function sync() {
    if (video && (link.state.phase !== 'open' || document.hidden)) {
      const wasRecording = recording !== undefined;
      current = undefined;
      clearTimeout(tail);
      tail = 0;
      if (wasRecording) void end(); else stop();
    }
    label();
  }
  const leave = () => { recording = undefined; acted = undefined; wholeRun = false; unwatch(); stop(); };
  document.addEventListener('visibilitychange',sync);
  window.addEventListener('pagehide',leave);
  // Starting a hardware encoder can take seconds the first time. Do it once,
  // on one blank picture, before the person presses Record. Nothing of the room is used.
  function warm() {
    if (warmed || !ready || document.hidden || video) return;
    warmed = true;
    const blank = document.createElement('canvas');
    blank.width = WIDTH;
    blank.height = HEIGHT;
    blank.getContext('2d')!.fillRect(0,0,WIDTH,HEIGHT);
    const encoder = new VideoEncoder({output() {}, error() {}});
    try {
      encoder.configure(VIDEO(sixty ? 60 : FPS));
      const picture = new VideoFrame(blank,{timestamp:0});
      try { encoder.encode(picture,{keyFrame:true}); } finally { picture.close(); }
      void encoder.flush().catch(() => {}).finally(() => { if (encoder.state !== 'closed') encoder.close(); });
    } catch { if (encoder.state !== 'closed') encoder.close(); }
  }
  if (typeof VideoEncoder !== 'undefined') void Promise.all([
    VideoEncoder.isConfigSupported(VIDEO(FPS)),
    VideoEncoder.isConfigSupported(VIDEO(60)).catch(()=>undefined),
    typeof AudioEncoder === 'undefined' ? undefined : AudioEncoder.isConfigSupported(AUDIO).catch(()=>undefined),
  ]).then(([v,v60,a])=>{
    ready=!!v.supported; sixty=!!v60?.supported; aac=!!a?.supported; label();
    // At the first quiet moment: it runs beside the room without holding up its drawing.
    if (window.requestIdleCallback) window.requestIdleCallback(warm, {timeout:1500}); else window.setTimeout(warm, 500);
  }).catch(()=>label());
  label();
  return {
    frame, restart: sync, channels: () => syncSources?.(), devices: () => syncSources?.(),
    active: () => video?.state === 'configured', recording: () => recording !== undefined, fps: () => fps,
    connect: (target: Clips) => { clips = target; },
    record, recordRun, endRun,
    /** What to paint over each recorded picture (the show's cards), or nothing. */
    overlay: (paint?: (ctx: CanvasRenderingContext2D, wide: number, high: number) => void) => { overlay = paint; },
    /** Stops everything and lets go of the link and the page. */
    dispose() {
      clearInterval(ticking);
      clearTimeout(autoStop);
      clearTimeout(tail);
      leave();
      for (const off of offs.splice(0)) off();
      document.removeEventListener('visibilitychange',sync);
      window.removeEventListener('pagehide',leave);
    },
  };
}
