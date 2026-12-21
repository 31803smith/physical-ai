// The club's own tracks, out loud (#428): a track of the crate is a title, a feel, a beat and its drops, and nobody heard it. Each is
// made here as it plays: its key, chords, bass and tune from its title, so a track always sounds like itself; its manner from its
// feel; on its beat from the first second, gathering before each drop and all of it after. No file, and nothing to load.
//   notesOf(track)                    what is played, in order
//   new ClubTrack(context, out, ...)  plays it from where it is, until stop()

export type Track = { title: string; feel: string; bpm: number; drops: number[];
  /** How full each second is, 0 to 9: what the lamp is told, and so what is heard. */
  energy?: number[] };
type Kind = 'kick' | 'clap' | 'hat' | 'open' | 'bass' | 'chord' | 'pluck' | 'lead' | 'rise' | 'boom';
export type Note = { t: number; kind: Kind; hz?: number; for?: number; gain: number; pan?: number; tone?: number };
export const TRACK_S = 30;

/** The manner each of the club's records is played in. */
export const SOUNDS_LIKE: Record<string, string> = {
  'Low Sun': 'warm', 'Glass Harbour': 'warm', 'Paper Lanterns': 'warm', 'Slow Tram Home': 'warm', 'Copper Lights': 'lift', 'Neon Tide': 'lift', 'Second Wind': 'lift', 'Open Window': 'lift',
  'Thunder Floor': 'peak', 'Hands to the Ceiling': 'peak', 'Red Siren': 'peak', 'Ten Thousand Volts': 'peak', 'Easy Now': 'breather', 'Cool Water': 'breather', 'Cotton Sky': 'breather', 'Long Exhale': 'breather',
  'Lights Up, Doors Open': 'closer', 'Goodnight Filament': 'closer', 'One for the Walk': 'closer', 'Homeward Smiling': 'closer', 'Static Garden': 'breather', 'Salt and Wire': 'lift', 'Heavy Feather': 'peak', 'Brick Dust': 'peak',
};

/** Numbers from a title: the same title, the same numbers. */
function chance(title: string): () => number {
  let seed = 2166136261;
  for (const letter of title) seed = Math.imul(seed ^ letter.codePointAt(0)!, 16777619) >>> 0;
  return () => { seed = (seed + 0x6d2b79f5) >>> 0; let x = Math.imul(seed ^ (seed >>> 15), 1 | seed); x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x; return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
}

// Each feel's manner. Scales in semitones from the key; chords by the scale's degree, four to a round.
const MINOR = [0, 2, 3, 5, 7, 8, 10], DORIAN = [0, 2, 3, 5, 7, 9, 10], MAJOR = [0, 2, 4, 5, 7, 9, 11];
type Manner = { scale: number[]; rounds: number[][]; bass: string[]; tune: number; hats: 'off' | 'eighths' | 'sixteenths' | 'soft'; kick: 'four' | 'half' | 'none'; chords: 'held' | 'offbeat' | 'stabs'; bright: number };
const MANNERS: Record<string, Manner> = {
  warm: { scale: DORIAN, rounds: [[0, 3, 0, 4], [0, 5, 3, 4], [0, 2, 3, 3]], bass: ['x..x..x...x.x...', 'x...x..x..x...x.', 'x..x....x..x..x.'], tune: 0.35, hats: 'off', kick: 'four', chords: 'offbeat', bright: 0.45 },
  lift: { scale: MINOR, rounds: [[0, 5, 2, 6], [0, 3, 5, 6], [5, 6, 0, 2]], bass: ['..x...x...x...x.', 'x.x.x.x.x.x.x.x.', '..xx..x...xx..x.'], tune: 0.7, hats: 'eighths', kick: 'four', chords: 'held', bright: 0.7 },
  peak: { scale: MINOR, rounds: [[0, 0, 5, 6], [0, 0, 3, 5], [0, 6, 5, 6]], bass: ['.xxx.xxx.xxx.xxx', '.xx.xx.x.xx.xx.x', '.x.x.xxx.x.x.xxx'], tune: 0.85, hats: 'sixteenths', kick: 'four', chords: 'stabs', bright: 0.95 },
  breather: { scale: DORIAN, rounds: [[0, 3, 5, 4], [3, 0, 4, 0], [0, 4, 3, 3]], bass: ['x.......x.......', 'x.....x...x.....', 'x.......x..x....'], tune: 0.5, hats: 'soft', kick: 'half', chords: 'held', bright: 0.35 },
  closer: { scale: MAJOR, rounds: [[0, 4, 5, 3], [3, 4, 0, 5], [5, 3, 0, 4]], bass: ['x..x..x.x..x..x.', 'x...x...x...x...', 'x..x..x...x...x.'], tune: 0.9, hats: 'eighths', kick: 'four', chords: 'held', bright: 0.75 },
  slow: { scale: MAJOR, rounds: [[0, 5, 3, 4], [0, 3, 0, 4]], bass: ['x...............', 'x.......x.......'], tune: 0.6, hats: 'soft', kick: 'none', chords: 'held', bright: 0.3 },
};

/** How full the track is at `t`, 0 to 1: never silent, gathering before a drop and all of it after; with no drop, a slow climb. */
export function fullness(track: Track, t: number): number {
  if (track.energy?.length) return 0.4 + 0.6 * (track.energy[Math.min(track.energy.length - 1, Math.floor(t))] / 9);
  const next = track.drops.find((one) => one > t), last = [...track.drops].reverse().find((one) => one <= t);
  const base = last == null ? 0.5 + Math.min(0.15, t / 80) : t - last < 14 ? 1 : 0.8;
  const out = t > TRACK_S - 5 ? 0.6 : 1;
  if (next != null && next - t < 6) return Math.max(0.45, 0.8 - (6 - (next - t)) * 0.03);
  if (!track.drops.length) return (t < 10 ? 0.55 : t < 22 ? 0.75 : 0.95) * out;
  return base * out;
}

export function notesOf(track: Track): Note[] {
  const pick = chance(track.title), of = <T,>(list: T[]): T => list[Math.floor(pick() * list.length)];
  const manner = MANNERS[track.feel] ?? MANNERS.lift, beat = 60 / track.bpm, step = beat / 4;
  const key = 45 + Math.floor(pick() * 8), round = of(manner.rounds), line = of(manner.bass), swing = track.feel === 'warm' ? 0.12 * beat : 0;
  const hz = (midi: number) => 440 * 2 ** ((midi - 69) / 12);
  const tone = (degree: number) => key + manner.scale[((degree % 7) + 7) % 7] + 12 * Math.floor(degree / 7);
  // the tune: two bars of it, over and over, its second half answered another way
  const motif = Array.from({ length: 16 }, (_, i) => (pick() < (i % 4 === 0 ? 0.85 : i % 2 ? 0.25 : 0.5) * (0.4 + manner.tune) ? of([0, 2, 4, 4, 6, 7, 9]) : null));
  const answer = motif.map((one, i) => (i < 8 ? one : pick() < 0.4 && one != null ? one + of([-2, 1, 2]) : one));
  const notes: Note[] = [], put = (t: number, note: Omit<Note, 't'>) => { if (t >= 0 && t < TRACK_S - 0.05) notes.push({ t, ...note }); };
  const drops = track.drops.map((at) => Math.round(at / beat) * beat);        // (on the beat nearest to where the room has it)
  for (let n = 0; n * step < TRACK_S; n += 1) {
    const t = n * step, s = n % 16, bar = Math.floor(n / 16), onBeat = n % 4 === 0, offBeat = n % 4 === 2;
    const full = fullness(track, t), before = Math.min(...drops.filter((one) => one > t + 1e-6).map((one) => one - t), 99);
    const hush = before <= beat + 1e-6, gathers = before <= 4 * beat + 1e-6, late = t + (n % 2 ? swing : 0);
    const chord = round[bar % 4], after = drops.some((one) => t >= one - 1e-6 && t - one < 14) || (!drops.length && full > 0.9);
    // drums: the beat is there from the first second; it drops out for the last bar before a drop, a roll in its place
    if (manner.kick !== 'none' && !gathers && (manner.kick === 'four' ? onBeat : s === 0 || s === 10)) put(t, { kind: 'kick', gain: 0.75 + 0.25 * full });
    if (manner.kick === 'four' && !gathers && full > 0.6 && (s === 4 || s === 12)) put(t, { kind: 'clap', gain: 0.5 * full });
    if (manner.kick === 'half' && s === 8 && !hush) put(t, { kind: 'clap', gain: 0.28 });
    if (gathers && !hush && (before > 2 * beat ? n % 2 === 0 : true)) put(t, { kind: 'clap', gain: 0.18 + 0.3 * (1 - before / (4 * beat)) });
    if (!hush && (manner.hats === 'off' || manner.hats === 'eighths' ? offBeat : false)) put(t, { kind: 'open', gain: 0.22 + 0.2 * full });
    if (!hush && ((manner.hats === 'eighths' && n % 2 === 0) || (manner.hats === 'sixteenths') || (manner.hats === 'off' && n % 2 === 1) || (manner.hats === 'soft' && offBeat))) put(late, { kind: 'hat', gain: (onBeat ? 0.1 : 0.16) * (0.5 + full / 2), pan: n % 4 === 1 ? -0.3 : 0.25 });
    // bass
    if (line[s] === 'x' && !gathers) put(late, { kind: 'bass', hz: hz(tone(chord) - 12 + (s === 14 && after ? 12 : 0)), for: step * (manner.kick === 'four' ? 0.95 : 3), gain: 0.55 + 0.25 * full, tone: manner.bright });
    // chords: held a bar, or short: off the beat, or in a figure of their own
    const struck = manner.chords === 'held' ? s === 0 : manner.chords === 'offbeat' ? s === 2 || s === 10 || (s === 7 && full > 0.6) : s === 0 || s === 3 || s === 6 || (s === 11 && after);
    if (struck && !hush) for (const [i, degree] of [0, 2, 4, 6].entries()) {
      if (manner.chords === 'stabs' && i === 3) continue;
      put(late, { kind: 'chord', hz: hz(tone(chord + degree) + 12), for: manner.chords === 'held' ? Math.min(16 * step * 0.98, before) : step * 1.8, gain: (manner.chords === 'held' ? 0.13 : 0.17) * (0.55 + full / 2), pan: [-0.5, 0.35, -0.15, 0.5][i], tone: manner.bright * full });
    }
    // the tune: a few of its notes at first, all of it once it drops
    const sung = (Math.floor(bar / 2) % 2 ? answer : motif)[Math.floor((n % 32) / 2)];
    if (n % 2 === 0 && sung != null && !hush && (after || n % 32 < 16 || full > 0.7)) put(late, { kind: after && manner.tune > 0.6 ? 'lead' : 'pluck', hz: hz(tone(chord + sung) + 24), for: step * (after ? 2.6 : 1.8), gain: (after ? 0.2 : 0.17) * (0.6 + 0.4 * full), pan: n % 8 < 4 ? -0.25 : 0.25, tone: manner.bright });
  }
  for (const at of drops) {
    const long = Math.min(4 * beat, at);
    put(at - long, { kind: 'rise', for: long - beat * 0.25, gain: 0.16 + 0.12 * manner.bright });
    put(at, { kind: 'boom', gain: 0.5 + 0.3 * manner.bright });
  }
  return notes.sort((a, b) => a.t - b.t);
}

/** What the notes go through: the drums as they are, the rest pulled down a little under each kick, a room around it, and a limit. */
export class Desk {
  readonly drums: GainNode; readonly music: GainNode; readonly echo: GainNode; readonly noise: AudioBuffer;
  readonly context: BaseAudioContext;
  constructor(context: BaseAudioContext, out: AudioNode) {
    this.context = context;
    const limit = context.createDynamicsCompressor(), make = (gain: number) => { const one = context.createGain(); one.gain.value = gain; return one; };
    limit.threshold.value = -9; limit.knee.value = 6; limit.ratio.value = 8; limit.attack.value = 0.004; limit.release.value = 0.16;
    this.drums = make(0.9); this.music = make(0.95); this.echo = make(0.3);
    const rate = context.sampleRate, hall = context.createBuffer(2, Math.floor(rate * 1.5), rate), random = chance('a room of concrete');
    for (let side = 0; side < 2; side += 1) { const data = hall.getChannelData(side); for (let i = 0; i < data.length; i += 1) data[i] = (random() * 2 - 1) * (1 - i / data.length) ** 3.2; }
    const room = context.createConvolver(); room.buffer = hall;
    this.noise = context.createBuffer(1, rate, rate); const data = this.noise.getChannelData(0); for (let i = 0; i < rate; i += 1) data[i] = random() * 2 - 1;
    this.drums.connect(limit); this.music.connect(limit); this.echo.connect(room).connect(limit); limit.connect(out);
  }

  play(note: Note, when: number) {
    const { context } = this, at = Math.max(when, context.currentTime), env = context.createGain(), last = note.for ?? 0.2;
    const shape = (attack: number, hold: number, release: number, peak = note.gain) => {
      env.gain.setValueAtTime(0.0001, at); env.gain.exponentialRampToValueAtTime(Math.max(0.0002, peak), at + attack);
      env.gain.setValueAtTime(Math.max(0.0002, peak), at + attack + hold); env.gain.exponentialRampToValueAtTime(0.0001, at + attack + hold + release);
      return at + attack + hold + release + 0.02;
    };
    const osc = (type: OscillatorType, hz: number, off: number, cents = 0) => { const one = context.createOscillator(); one.type = type; one.frequency.setValueAtTime(hz, at); one.detune.value = cents; one.start(at); one.stop(off); return one; };
    const hiss = (off: number) => { const one = context.createBufferSource(); one.buffer = this.noise; one.loop = true; one.start(at, (at * 7.3) % 0.9); one.stop(off); return one; };
    const filter = (type: BiquadFilterType, hz: number, q = 0.7) => { const one = context.createBiquadFilter(); one.type = type; one.frequency.setValueAtTime(hz, at); one.Q.value = q; return one; };
    const placed = (bus: AudioNode, echo = 0) => {
      let end: AudioNode = env;
      if (note.pan && context.createStereoPanner) { const pan = context.createStereoPanner(); pan.pan.value = note.pan; env.connect(pan); end = pan; }
      end.connect(bus);
      if (echo) { const send = context.createGain(); send.gain.value = echo; end.connect(send).connect(this.echo); }
    };
    if (note.kind === 'kick') {
      const off = shape(0.002, 0.03, 0.26), one = osc('sine', 165, off); one.frequency.exponentialRampToValueAtTime(47, at + 0.09); one.connect(env); placed(this.drums);
      this.music.gain.cancelScheduledValues(at); this.music.gain.setValueAtTime(0.5, at); this.music.gain.linearRampToValueAtTime(0.95, at + 0.2);
    } else if (note.kind === 'clap') { hiss(shape(0.002, 0.012, 0.15)).connect(filter('bandpass', 1750, 0.9)).connect(env); placed(this.drums, 0.5);
    } else if (note.kind === 'hat' || note.kind === 'open') { hiss(shape(0.001, 0.004, note.kind === 'hat' ? 0.04 : 0.14)).connect(filter('highpass', note.kind === 'hat' ? 8200 : 6800)).connect(env); placed(this.drums);
    } else if (note.kind === 'bass') {
      const off = shape(0.006, last * 0.5, last * 0.5 + 0.04), low = filter('lowpass', 260 + 900 * (note.tone ?? 0.5), 2); low.frequency.exponentialRampToValueAtTime(140, at + last + 0.04);
      osc((note.tone ?? 0) > 0.6 ? 'sawtooth' : 'triangle', note.hz!, off).connect(low); osc('sine', note.hz!, off).connect(env); low.connect(env); placed(this.music);
    } else if (note.kind === 'chord') {
      const held = last > 0.8, off = shape(held ? 0.12 : 0.008, held ? Math.max(0, last - 0.35) : 0.04, held ? 0.4 : last), low = filter('lowpass', 500 + 3600 * (note.tone ?? 0.5), 0.8);
      if (!held) low.frequency.exponentialRampToValueAtTime(420, at + last);
      osc('sawtooth', note.hz!, off, -7).connect(low); osc('sawtooth', note.hz!, off, 8).connect(low); low.connect(env); placed(this.music, 0.35);
    } else if (note.kind === 'pluck') { const off = shape(0.004, 0.01, last + 0.1); osc('triangle', note.hz!, off).connect(env); osc('sine', note.hz! * 2, off).connect(env); placed(this.music, 0.6);
    } else if (note.kind === 'lead') {
      const off = shape(0.008, last * 0.45, last * 0.6), low = filter('lowpass', 1800 + 3200 * (note.tone ?? 0.5), 1);
      osc('sawtooth', note.hz!, off, -6).connect(low); osc('square', note.hz!, off, 6).connect(low); low.connect(env); placed(this.music, 0.5);
    } else if (note.kind === 'rise') {
      const high = filter('bandpass', 500, 1.1); high.frequency.exponentialRampToValueAtTime(7500, at + last);
      env.gain.setValueAtTime(0.0001, at); env.gain.exponentialRampToValueAtTime(note.gain, at + last); env.gain.linearRampToValueAtTime(0.0001, at + last + 0.03);
      hiss(at + last + 0.05).connect(high).connect(env); placed(this.drums, 0.3);
    } else { const off = shape(0.003, 0.05, 1.4), one = osc('sine', 90, off); one.frequency.exponentialRampToValueAtTime(32, at + 0.7); one.connect(env); hiss(off).connect(filter('lowpass', 2600)).connect(env); placed(this.drums, 0.4); }
  }
}

/** A track as it plays: its notes handed over a little ahead, from where the room has it. */
export class ClubTrack {
  private readonly out: GainNode; private readonly desk: Desk; private readonly notes: Note[]; private readonly began: number; private next = 0; private timer = 0;
  private readonly context: AudioContext;
  readonly track: Track;
  private readonly rate: number;
  constructor(context: AudioContext, to: AudioNode, track: Track, position = 0, rate = 1) {
    this.context = context;
    this.track = track;
    this.rate = rate;
    this.out = context.createGain(); this.out.connect(to); this.desk = new Desk(context, this.out);
    this.notes = notesOf(track); this.began = context.currentTime + 0.05 - position / rate;
    this.next = this.notes.findIndex((one) => one.t >= position); if (this.next < 0) this.next = this.notes.length;
    this.ahead(); this.timer = window.setInterval(() => this.ahead(), 120);
  }

  private ahead() {
    const until = (this.context.currentTime - this.began + (document.hidden ? 2.5 : 0.6)) * this.rate;       // (a page out of sight is woken once a second)
    for (; this.next < this.notes.length && this.notes[this.next].t < until; this.next += 1) this.desk.play(this.notes[this.next], this.began + this.notes[this.next].t / this.rate);
  }

  stop() {
    window.clearInterval(this.timer);
    const now = this.context.currentTime; this.out.gain.setValueAtTime(this.out.gain.value, now); this.out.gain.linearRampToValueAtTime(0, now + 0.15);
    window.setTimeout(() => this.out.disconnect(), 400);
  }
}
