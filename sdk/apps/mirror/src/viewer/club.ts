import type { LiveLamp } from './lamp';
import type { Stage } from './people';
import { ClubTrack, SOUNDS_LIKE, TRACK_S, type Track } from './clubtrack';

type Song = {
  state: string; title?: string; cue?: number; bpm?: number; drops_at_s?: number[];
  energy?: number[]; started_s?: number; position_s?: number; length_s?: number;
};

type RecordInfo = { title: string; energy?: number[] };

// The simulator owns the transport. A repeated "playing" message announces
// the next cue while the current song is still playing.
export function connectClub({ link, lamp }: {
  lamp: LiveLamp;
  link: { subscribe(topic: string, on: (message: unknown) => void): () => void };
}) {
  let context: AudioContext | undefined, output: GainNode | undefined;
  let current: ClubTrack | undefined, song: Song | undefined;
  let crate: RecordInfo[] = [];
  let elapsed = 0, stamp = performance.now(), rate = 1, start = 0;
  let running = false, paused = false, volume = 1;
  let tell: ((message: unknown) => void) | undefined;
  const clock = () => elapsed + (paused || !running ? 0 : (performance.now() - stamp) * rate / 1000);
  const position = () => Math.max(0, clock() - start);
  const stop = () => { current?.stop(); current = undefined; };
  const sound = () => {
    let enabled = true;
    try { enabled = localStorage.getItem('pg-sound') !== 'off'; } catch { /* private window */ }
    if (context && output) output.gain.setTargetAtTime(enabled ? 0.7 * volume : 0, context.currentTime, 0.02);
  };
  const play = () => {
    if (song?.state !== 'playing' || !song.title || current || paused || !running || context?.state !== 'running' || !output) return;
    const offset = position();
    if (offset >= (song.length_s ?? TRACK_S)) return;
    const title = song.title;
    const energy = song.energy ?? crate.find(item => item?.title === title)?.energy;
    const track: Track = {
      title, feel: Object.hasOwn(SOUNDS_LIKE, title) ? SOUNDS_LIKE[title] : 'lift',
      bpm: song.bpm && song.bpm > 30 && song.bpm < 260 ? song.bpm : 120,
      drops: Array.isArray(song.drops_at_s) ? song.drops_at_s.filter(Number.isFinite) : [],
      energy: Array.isArray(energy) && energy.every(Number.isFinite) ? energy : undefined,
    };
    current = new ClubTrack(context, output, track, offset, rate);
  };
  const wake = () => {
    if (!context) {
      context = new AudioContext();
      output = context.createGain();
      output.gain.value = 0;
      output.connect(context.destination);
      sound();
      context.onstatechange = () => context?.state === 'running' ? play() : stop();
    }
    if (context.state === 'suspended') void context.resume().catch(() => {});
    play();
  };
  const show = () => {
    if (song) tell?.({ ...song, position_s: position(), position });
  };
  lamp.office.listen((topic, on) => {
    if (topic !== 'music/now') return link.subscribe(topic, on);
    tell = on;
    show();
    return () => { tell = undefined; };
  });
  const offs = [
    link.subscribe('sim/facts', message => {
      const records = (message as {crate?: RecordInfo[]})?.crate;
      if (Array.isArray(records)) crate = records;
    }),
    link.subscribe('sim/stage', message => {
      const stage = message as Stage;
      if (typeof stage?.elapsed_s !== 'number') return;
      const speed = stage.speed && stage.speed > 0 ? Math.min(stage.speed, 100) : 1;
      if (!stage.playing || stage.paused || rate !== speed) stop();
      elapsed = stage.elapsed_s;
      stamp = performance.now();
      rate = speed;
      running = !!stage.playing;
      paused = !!stage.paused;
      if (!running && song) { song = { state: 'stopped' }; show(); }
      play();
    }),
    link.subscribe('music/now', message => {
      const next = message as Song;
      if (!next?.state) return;
      const same = next.state === 'playing' && song?.state === 'playing' && next.title === song.title && next.cue === song.cue;
      if (!same) {
        stop();
        start = next.started_s ?? clock() - (next.position_s ?? 0);
      }
      song = next;
      show();
      if (song.state === 'playing') play();
    }),
    link.subscribe('music/volume', message => {
      volume = (message as {level?: string})?.level === 'low' ? 0.4 : 1;
      sound();
    }),
  ];
  window.addEventListener('pg-sound', sound);
  window.addEventListener('pointerdown', wake, true);
  window.addEventListener('keydown', wake, true);
  if (navigator.userActivation?.hasBeenActive) wake();
  return () => {
    for (const off of offs) off();
    window.removeEventListener('pointerdown', wake, true);
    window.removeEventListener('keydown', wake, true);
    window.removeEventListener('pg-sound', sound);
    stop();
    if (context) { context.onstatechange = null; void context.close(); }
  };
}
