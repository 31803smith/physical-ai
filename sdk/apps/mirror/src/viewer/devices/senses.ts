// The person's own camera, microphone and speaker, lent to their robot while each switch is on (devices/Devices.tsx).
// Ported from Mirror's browser senses (physical-ai sdk/apps/mirror/src/browser.ts, cameraSource.ts, capture.ts), for a
// robot reached through a bridge, whose simulator may have no voice of its own:
//
//   camera    the webcam becomes the robot's camera: frames on camera/jpeg, five a second, 320 px wide, after the
//             simulator gives this page the camera's turn (sim/camera, answered on sim/camera/source), in place of
//             the lamp's own view of the 3D room (mirror/eye.ts) until the switch is off.
//   mic       the microphone becomes the robot's ears: how loud it is on ears/level, ten times a second, and the
//             words said, as the browser's own speech recognition hears them, said in the room (sim/sense hear).
//   speaker   what the robot says (voice/said) is spoken here: in its own voice when the simulator has one
//             (sim/speech), else in the browser's; and in a simulated room, what its people say (sim/stage's lines),
//             each in a browser voice of their own, in their own language (moment-text.ts voiceFor); a say step with
//             `audio` (the URL of the line recorded once, for its test and variant) plays that file instead.
//
// Nothing is opened before its switch is pressed, the browser asks its own permission, and every switch lets go of its
// device when turned off, when the link goes, or when the page leaves.
import type { Link } from '../../link';
import { spokenWords, voiceFor } from '../../moment-text';
import { hushed, isCovered } from '../covered';

export type Device = 'camera' | 'mic' | 'speaker';
/** off; asking: the browser's permission or the robot's turn is awaited; on; or a problem said in `why`. */
export type DeviceState = 'off' | 'asking' | 'on' | 'failed';
export type Senses = Record<Device, DeviceState> & { why: string };
type Step = { at?: number; do?: string; who?: string; text?: string; locale?: string; audio?: string; then?: Step[]; else?: Step[] };
/** A moment's steps and those inside its `if` steps' branches (their times are the moment's own). */
const every = (steps: Step[]): Step[] => steps.flatMap((one) => [one, ...every(one?.then ?? []), ...every(one?.else ?? [])]);
type Person = { id?: string; name?: string; locale?: string; request?: number; speaking?: boolean };
/** macOS's novelty voices ("Bad News", "Bubbles") and its old Eloquence voices ("Grandma", "Shelley"): never a guest's. */
const NOVELTY = /^(Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Good News|Jester|Organ|Superstar|Trinoids|Whisper|Wobble|Zarvox|Eddy|Flo|Grandma|Grandpa|Reed|Rocko|Sandy|Shelley)\b/;
/** A line's language where its writing says it: Japanese. */
const tongueOf = (text: string) => /[\u3040-\u30ff\u4e00-\u9fff]/.test(text) ? 'ja-JP' : undefined;

const FRAME_EVERY_MS = 200, FRAME_WIDE = 320, KEEP_EVERY_MS = 1000, SETTLE_MS = 2000, LEVEL_EVERY_MS = 100, FLOOR_DB = -60;

const stamp = () => { const now = Date.now(); return { sec: Math.floor(now / 1000), nsec: (now % 1000) * 1e6 }; };
const why = (error: unknown) => error instanceof DOMException && error.name === 'NotAllowedError'
  ? 'blocked: allow it in the browser’s site settings, then press it again'
  : error instanceof DOMException && error.name === 'NotFoundError' ? 'not found on this computer'
  : error instanceof Error ? error.message : String(error);

type Recognition = {
  continuous: boolean; interimResults: boolean; lang: string;
  onresult: ((event: { resultIndex: number; results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => void) | null;
  onend: (() => void) | null; onerror: ((event: { error: string }) => void) | null;
  start(): void; stop(): void; abort(): void;
};
const Recognizer = (): (new () => Recognition) | undefined =>
  (window as unknown as { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition }).SpeechRecognition
  ?? (window as unknown as { webkitSpeechRecognition?: new () => Recognition }).webkitSpeechRecognition;

export function senses(link: Link, told: (now: Senses) => void, lampOnly = false) {
  const state: Senses = { camera: 'off', mic: 'off', speaker: 'off', why: '' };
  const set = (device: Device, now: DeviceState, said = '') => {
    state[device] = now;
    const named = device === 'mic' ? 'Microphone' : device === 'camera' ? 'Camera' : 'Speaker';
    // (a device's own problem stays until that device changes: another one turning on, as This computer turns all three on
    // at once, does not hide it)
    state.why = said ? `${named} ${said}` : now === 'failed' || !state.why.startsWith(named) ? state.why : '';
    told({ ...state });
  };
  const has = (name: string) => [...link.services.values()].some((service) => service.name === name);
  // (each device has a turn: a permission answered after its switch was turned off opens nothing)
  const turn = { camera: 0, mic: 0, speaker: 0 };
  const stops: Record<Device, () => void> = { camera: () => {}, mic: () => {}, speaker: () => {} };

  // ---- camera: the robot's camera is this webcam while the simulator gives this page its turn
  const camera = async () => {
    const mine = ++turn.camera;
    set('camera', 'asking');
    let stream: MediaStream | null = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
      if (mine !== turn.camera) { stream.getTracks().forEach((track) => track.stop()); return; }
      const video = document.createElement('video');
      video.muted = true;
      video.playsInline = true;
      video.srcObject = stream;
      await video.play();
      if (mine !== turn.camera) { stream.getTracks().forEach((track) => track.stop()); return; }
      const canvas = document.createElement('canvas');
      canvas.width = FRAME_WIDE;
      canvas.height = Math.round((FRAME_WIDE * video.videoHeight) / video.videoWidth) || 240;
      const context = canvas.getContext('2d')!;
      // The camera's turn, asked for with one id and asked again each second while the switch is on, as the lamp's own
      // eye keeps it (mirror/eye.ts): a slow frame never loses it to the sim's 3 s, and the eye, which asks only when no
      // page has the camera, waits until this switch is off. Another page that takes it in between ends this one.
      const id = crypto.randomUUID();
      const ask = () => { if (link.state.phase === 'open') { try { link.publish('sim/camera', { on: true, id }); } catch { /* again in a second */ } } };
      // (the eye, on the same link, may have asked to keep the camera just before this switch did: in the switch's first
      // two seconds another id is that late ask, and the next ask here takes the camera back; after them, another page)
      let since = 0;
      const off = link.subscribe('sim/camera/source', (message) => {
        const { source, id: whose } = (message ?? {}) as { source?: string; id?: string };
        if (source === 'webcam' && whose === id) { if (state.camera !== 'on') { since = performance.now(); set('camera', 'on'); } }
        else if (source === 'webcam' && state.camera === 'on' && performance.now() - since > SETTLE_MS) {
          stopCamera();
          set('camera', 'failed', 'was taken by another page of yours');
        }
      });
      ask();
      const keep = window.setInterval(ask, KEEP_EVERY_MS);
      const timer = window.setInterval(() => {
        if (link.state.phase !== 'open' || state.camera !== 'on') return;
        context.drawImage(video, 0, 0, canvas.width, canvas.height);
        // (made at once: toBlob's answer waits behind the room's drawing on a busy page, longer than the sim waits)
        const data = canvas.toDataURL('image/jpeg', 0.7).split(',', 2)[1];
        if (data) link.publish('camera/jpeg', { timestamp: stamp(), frame_id: 'webcam', data, format: 'jpeg' });
      }, FRAME_EVERY_MS);
      const open = stream;
      const stopCamera = () => {
        window.clearInterval(keep);
        window.clearInterval(timer);
        off();
        open.getTracks().forEach((track) => track.stop());
        video.srcObject = null;
        if (link.state.phase === 'open') { try { link.publish('sim/camera', { on: false }); } catch { /* the simulator lets go by itself */ } }
      };
      stops.camera = stopCamera;
    } catch (error) {
      stream?.getTracks().forEach((track) => track.stop());
      if (mine === turn.camera) set('camera', 'failed', why(error));
    }
  };

  // ---- mic: the robot's ears are this microphone: its loudness, and the words the browser hears in it
  const mic = async () => {
    const mine = ++turn.mic;
    set('mic', 'asking');
    let stream: MediaStream | null = null, context: AudioContext | null = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true }, video: false });
      if (mine !== turn.mic) { stream.getTracks().forEach((track) => track.stop()); return; }
      context = new AudioContext();
      await context.resume();
      const source = context.createMediaStreamSource(stream);
      const meter = context.createAnalyser();
      meter.fftSize = 2048;
      source.connect(meter);
      const samples = new Float32Array(meter.fftSize);
      const level = window.setInterval(() => {
        meter.getFloatTimeDomainData(samples);
        let power = 0;
        for (const value of samples) power += value * value;
        const db = Math.max(FLOOR_DB, 20 * Math.log10(Math.sqrt(power / samples.length) || 1e-6));
        if (link.state.phase === 'open') link.publish('ears/level', { level_db: Math.round(db * 10) / 10, floor_db: FLOOR_DB, own_voice: false });
      }, LEVEL_EVERY_MS);
      // The words: the browser's own recognition, started again whenever it stops by itself (a pause, a minute).
      const Make = Recognizer();
      let words: Recognition | null = null, listening = true;
      if (Make) {
        const listen = () => {
          if (!listening || mine !== turn.mic) return;
          words = new Make();
          words.continuous = true;
          words.interimResults = false;
          words.lang = navigator.language || 'en-US';
          words.onresult = (event) => {
            for (let i = event.resultIndex; i < event.results.length; i += 1) {
              const said = event.results[i];
              const text = said.isFinal ? said[0].transcript.trim() : '';
              if (!text || link.state.phase !== 'open') continue;
              // (said by the room's person through the sim's own ears, as Hear's box and `python -m pai.sim_worker hear` say words, so the
              // lamp hears them as it hears anyone; straight onto voice/heard only where there is no such service)
              if (has('sim/sense')) void link.call('sim/sense', { sense: 'hear', value: text }).catch(() => {});
              else link.publish('voice/heard', { text, finished: true });
            }
          };
          words.onerror = (event) => { if (event.error === 'not-allowed' || event.error === 'service-not-allowed') listening = false; };
          words.onend = () => { if (listening) window.setTimeout(listen, 250); };
          try { words.start(); } catch { /* started already */ }
        };
        listen();
      }
      const open = stream, audio = context;
      stops.mic = () => {
        listening = false;
        try { words?.abort(); } catch { /* over */ }
        window.clearInterval(level);
        open.getTracks().forEach((track) => track.stop());
        void audio.close().catch(() => {});
        if (link.state.phase === 'open') link.publish('ears/level', { level_db: FLOOR_DB, floor_db: FLOOR_DB, own_voice: false });
      };
      set('mic', 'on', Make ? '' : 'hears how loud it is, not words: this browser has no speech recognition (Chrome has)');
    } catch (error) {
      stream?.getTracks().forEach((track) => track.stop());
      if (context) void context.close().catch(() => {});
      if (mine === turn.mic) set('mic', 'failed', why(error));
    }
  };

  // ---- speaker: what the robot says, spoken here
  const speaker = () => {
    const mine = ++turn.speaker;
    const context = hushed(new AudioContext());   // (quiet while the grid of rooms covers the room: covered.ts)
    if (!isCovered()) void context.resume().catch(() => {});
    // (turned on before the page was pressed, as This computer does on entering: it may play from the first press on)
    const wake = () => { if (!isCovered()) void context.resume().catch(() => {}); };
    window.addEventListener('pointerdown', wake, { once: true, capture: true });
    let playing: AudioBufferSourceNode | null = null, chain = Promise.resolve(), waiting = 0, voiceless = false;
    const voice = (text: string, who?: string, lang?: string, file?: string, persona?: string) => {
      if (waiting >= 5) return;                     // (a robot that talks faster than it can be spoken: the rest is captions)
      waiting += 1;
      // Prepare the next line while earlier audio plays. Only playback must be serial.
      const prepared = persona && has('sim/speech')
        ? link.call('sim/speech', { text, voice: persona }, 30_000).catch(() => undefined)
        : undefined;
      chain = chain.then(async () => {
        if (mine !== turn.speaker) return;
        // (the simulator's own voice where it has one that answers; a sim whose voice fails, as one whose relay is the
        // a silent simulator, says this line and the rest in the browser's voice)
        let reply: { pcm: string; rate: number } | undefined, buffer: AudioBuffer | undefined;
        // (a line recorded once for its test, the say step's `audio`: played as it is; one that fails to load is spoken)
        if (file) {
          try { buffer = await context.decodeAudioData(await (await fetch(file)).arrayBuffer()); } catch { buffer = undefined; }
          if (mine !== turn.speaker) return;
        }
        if (persona) {
          reply = await prepared as typeof reply;
          if (mine !== turn.speaker) return;
        } else if (!lampOnly && !buffer && !who && has('sim/speech') && !voiceless) {
          try { reply = (await link.call('sim/speech', { text }, 30_000)) as { pcm: string; rate: number }; }
          catch { voiceless = true; }
          if (mine !== turn.speaker) return;
        }
        if (!buffer && reply?.pcm) {
          const bytes = Uint8Array.from(atob(reply.pcm), (one) => one.charCodeAt(0));
          const view = new DataView(bytes.buffer);
          buffer = context.createBuffer(1, Math.max(1, bytes.length >> 1), reply.rate);
          const out = buffer.getChannelData(0);
          for (let i = 0; i < bytes.length >> 1; i += 1) out[i] = view.getInt16(i * 2, true) / 32768;
        }
        if (buffer) {
          const sound = buffer;
          await new Promise<void>((over) => {
            playing = context.createBufferSource();
            playing.buffer = sound;
            playing.connect(context.destination);
            playing.onended = () => over();
            playing.start();
          });
        } else if ('speechSynthesis' in window) {
          await new Promise<void>((over) => {
            const line = new SpeechSynthesisUtterance(text);
            lang ??= tongueOf(text);                  // (the lamp's own words: Japanese in a Japanese voice)
            if (lang) line.lang = lang;
            const voices = speechSynthesis.getVoices(), real = voices.filter((one) => !NOVELTY.test(one.name));
            const all = real.length ? real : voices, tongue = lang?.split('-')[0];
            const own = who ? voiceFor(who, tongue && tongue !== 'en' ? all.filter((one) => one.lang.startsWith(tongue)) : all) : undefined;
            if (own) line.voice = own;
            line.onend = line.onerror = () => over();
            speechSynthesis.speak(line);
          });
        }
      }).catch(() => { /* this line unsaid: the next one is tried */ }).finally(() => { waiting -= 1; });
    };
    const off = link.subscribe('voice/said', (message) => {
      const said = message as { text?: unknown; finished?: unknown; voice?: string };
      if (typeof said?.text === 'string' && said.text.trim() && said.finished !== false) voice(said.text.trim(), undefined, undefined, undefined, said.voice);
    });
    // (the room's people: each line a person starts saying, from when Sound was turned on. sim/stage says who started a
    // line (their request number goes up); the words are the say step's own, from the scene the sim plays (sim/scene),
    // since a step with a caption shows its caption among the lines and not the words; else the line's words)
    let scene: { moments?: { name?: string; steps?: Step[] }[] } | null = null;
    const asked = new Map<string, number>();
    const offScene = link.subscribe('sim/scene', (message) => { scene = message as typeof scene; });
    const offPeople = link.subscribe('sim/stage', (message) => {
      if (lampOnly) return;
      const now = (message ?? {}) as { moment?: string; elapsed_s?: number; lines?: unknown; people?: Person[] };
      const lines = Array.isArray(now.lines) ? now.lines.filter((one): one is string => typeof one === 'string') : [];
      for (const one of Array.isArray(now.people) ? now.people : []) {
        if (!one?.id) continue;
        // (each test's people afresh: a person seen first is quiet so far, or was already speaking when Sound came on)
        const key = `${now.moment ?? ''}|${one.id}`, request = typeof one.request === 'number' ? one.request : 0;
        const had = asked.get(key);
        asked.set(key, request);
        if (request === (had ?? (one.speaking ? request : 0)) || !one.speaking) continue;
        const steps = every(scene?.moments?.find((each) => each?.name === now.moment)?.steps ?? []);
        const t = now.elapsed_s ?? 0;
        const step = steps.filter((each) => each?.do === 'say' && each.who === one.id && typeof each.text === 'string'
          && typeof each.at === 'number' && each.at <= t + 0.5).sort((a, b) => b.at! - a.at!)[0];
        const name = one.name || one.id;
        const words = step?.text ?? lines.map((line) => line.startsWith(name + ' say') ? spokenWords(line) : undefined).filter(Boolean).at(-1);
        if (words) voice(words, name, tongueOf(words) || step?.locale || one.locale, step?.audio);
      }
    });
    stops.speaker = () => {
      window.removeEventListener('pointerdown', wake, true);
      off();
      offScene();
      offPeople();
      try { playing?.stop(); } catch { /* over */ }
      if ('speechSynthesis' in window) speechSynthesis.cancel();
      void context.close().catch(() => {});
    };
    set('speaker', 'on');
  };

  const start: Record<Device, () => void> = { camera: () => void camera(), mic: () => void mic(), speaker };
  const stop = (device: Device) => {
    turn[device] += 1;
    stops[device]();
    stops[device] = () => {};
    set(device, 'off');
  };
  return {
    /** Turn a device on or off: its switch was pressed. */
    toggle(device: Device) {
      if (state[device] === 'off' || state[device] === 'failed') start[device]();
      else stop(device);
    },
    /** Everything let go: the link or the page is leaving. */
    dispose() { for (const device of ['camera', 'mic', 'speaker'] as const) if (state[device] !== 'off') stop(device); },
  };
}
