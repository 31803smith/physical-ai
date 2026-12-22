// One local sprite. No fetches to sound libraries or voice services.
const sprite = new URL('./comedy.mp3', import.meta.url);
const clips = {
  chuckle: [0, 2.58], laugh: [2.68, 3.18], roar: [5.96, 3.16], burst: [9.22, 2.46],
  groan: [11.78, 1.94], room: [13.82, 12], glass: [25.92, .85], mic: [26.87, .92],
  thud: [27.89, .29], drumroll: [28.28, 1.55], rimshot: [29.93, 1.55], sting: [31.58, 1.25],
};
type Clip = keyof typeof clips;
type Value = Record<string, unknown>;
export type ComedyCue = { t: number; topic: string; value: Value };
type Hit = { clip: Clip; gain: number; duration: number };
const level = (n: unknown) => typeof n === 'number' && Number.isFinite(n) ? Math.min(1, Math.max(0, n)) : .5;

export function effect({ topic, t, value: v }: ComedyCue): Hit | undefined {
  const hit = (clip: Clip, gain: number, duration = clips[clip][1]) => ({ clip, gain, duration });
  if (topic === 'crowd/laughter') {
    const size = level(v.level);
    if (!size || (v.kind !== 'laugh' && v.kind !== 'groan')) return;
    const clip = v.kind === 'groan' ? 'groan' : size < .34 ? 'chuckle' : size < .7 ? 'laugh'
      : Math.round(t * 1000) % 2 ? 'burst' : 'roar';
    const length = typeof v.duration_s === 'number' && Number.isFinite(v.duration_s) ? v.duration_s : clips[clip][1];
    if (length > 0) return hit(clip, .25 + .55 * size, Math.min(8, length));
  }
  if (topic === 'comedy/sound' && (v.kind === 'rimshot' || v.kind === 'drumroll' || v.kind === 'sting'))
    return hit(v.kind, .55);
  if (topic === 'world/contact' && (v.event === 'hit' || v.event === 'fell')) {
    const pair = [v.a, v.b];
    if (pair.includes('glass')) return hit('glass', .42);
    if (pair.includes('mic-stand')) return hit('mic', .58);
    if (pair.includes('stool')) return hit('thud', .5);
  }
  return undefined;
}

const enabled = () => {
  try { return localStorage.getItem('pg-sound') !== 'off'; } catch { return true; }
};

function mixer() {
  let ctx: AudioContext | undefined, master: GainNode | undefined, bed: GainNode | undefined;
  let bank: AudioBuffer | undefined, disposed = false, running = false, speed = 1, time = 0;
  let mood = .5, quietUntil = 0;
  let speaking: SpeechSynthesisUtterance | undefined;
  const active = new Set<AudioBufferSourceNode>();
  const recent = new Map<Clip, number>();
  const pending: ComedyCue[] = [];
  const hush = () => {
    if (speaking) { speaking = undefined; window.speechSynthesis.cancel(); }
  };
  function clear() {
    for (const node of active) node.stop();
    active.clear();
    bed = undefined;
    pending.length = 0;
    recent.clear();
    quietUntil = 0;
    hush();
  }
  function volume() {
    if (!enabled()) hush();
    if (ctx && master) master.gain.setTargetAtTime(enabled() ? .78 : 0, ctx.currentTime, .012);
  }
  function chatter() {
    if (!ctx || !bed) return;
    const amount = (.04 + .09 * (1 - mood)) * (quietUntil > time ? .26 : 1);
    bed.gain.setTargetAtTime(amount, ctx.currentTime, .09);
  }
  function play(hit: Hit, age: number) {
    if (!ctx || !master || !bank || !running || active.size >= 12) return;
    const [start, length] = clips[hit.clip], loop = hit.clip === 'room';
    const rate = loop ? 1 : Math.min(2, Math.max(.75, speed));
    const left = (hit.duration - age) / speed;
    if (!loop && left <= 0) return;
    const source = ctx.createBufferSource(), gain = ctx.createGain();
    source.buffer = bank;
    source.playbackRate.value = rate;
    source.connect(gain).connect(master);
    const now = ctx.currentTime;
    gain.gain.value = 0;
    if (loop) { bed = gain; chatter(); }
    else {
      const duration = Math.min(left, hit.duration, 8);
      gain.gain.linearRampToValueAtTime(hit.gain, now + Math.min(.008, duration / 4));
      gain.gain.setValueAtTime(hit.gain, now + duration * .76);
      gain.gain.linearRampToValueAtTime(0, now + duration);
    }
    source.loop = loop || hit.duration > length || speed < 1;
    source.loopStart = start;
    source.loopEnd = start + length;
    active.add(source);
    source.onended = () => { active.delete(source); source.disconnect(); gain.disconnect(); };
    const offset = start + age % length;
    if (loop) source.start(now, offset);
    else {
      const span = Math.min(left, hit.duration, 8) * rate;
      source.start(now, offset, source.loop ? span : Math.min(span, start + length - offset));
    }
  }
  function sound(cue: ComedyCue) {
    if (!running || !cue.value) return;
    if (cue.topic === 'crowd/mood') { mood = level(cue.value.level); chatter(); return; }
    if (cue.topic === 'voice/said') {
      const text = cue.value.text;
      if (typeof text !== 'string' || !text.trim()) return;
      quietUntil = cue.t + Math.max(1, text.length / 14);
      chatter();
      // Live practice already has the lamp speaker. Replay uses the same
      // browser fallback for the lamp only. Guest lines remain captions.
      if (cue.value.replay && enabled() && 'speechSynthesis' in window && time - cue.t < .5) {
        hush();
        const line = new SpeechSynthesisUtterance(text);
        speaking = line;
        line.rate = Math.max(.5, Math.min(2, speed));
        line.onend = line.onerror = () => { if (speaking === line) speaking = undefined; };
        window.speechSynthesis.speak(line);
      }
      return;
    }
    const hit = effect(cue);
    if (!hit) return;
    if (!bank) { if (pending.length < 32) pending.push(cue); return; }
    if (cue.t - (recent.get(hit.clip) ?? -Infinity) < .15) return;
    recent.set(hit.clip, cue.t);
    play(hit, Math.max(0, time - cue.t));
  }
  function start() {
    if (!running || !bank || !ctx || ctx.state !== 'running' || bed) return;
    play({ clip: 'room', duration: Infinity, gain: 1 }, time);
    for (const cue of pending.splice(0)) sound(cue);
  }
  function wake() {
    if (disposed || !window.AudioContext) return;
    if (!ctx) {
      const audio = ctx = new AudioContext();
      master = audio.createGain();
      master.gain.value = 0;
      master.connect(audio.destination);
      volume();
      audio.onstatechange = start;
      void fetch(sprite).then(r => {
        if (!r.ok) throw Error('HTTP ' + r.status);
        return r.arrayBuffer();
      }).then(bytes => audio.decodeAudioData(bytes)).then(data => {
        if (!disposed) { bank = data; start(); }
      }).catch(error => { if (!disposed) console.warn('Comedy sound unavailable', error); });
    }
    if (ctx.state === 'suspended') void ctx.resume().catch(() => {});
    start();
  }
  window.addEventListener('pointerdown', wake, true);
  window.addEventListener('keydown', wake, true);
  window.addEventListener('pg-sound', volume);
  if (navigator.userActivation?.hasBeenActive) wake();
  return {
    sound,
    clock(t: number, playing: boolean, rate: number) {
      if (t < time || (running && (!playing || speed !== rate))) clear();
      if (t < time || !playing) mood = .5;
      const ducked = quietUntil > time;
      time = t;
      speed = rate > 0 ? rate : 1;
      running = playing;
      if (ducked !== (quietUntil > time)) chatter();
      start();
    },
    dispose() {
      disposed = true;
      clear();
      window.removeEventListener('pointerdown', wake, true);
      window.removeEventListener('keydown', wake, true);
      window.removeEventListener('pg-sound', volume);
      if (ctx) { ctx.onstatechange = null; void ctx.close(); }
    },
  };
}

export function liveComedy(link: { subscribe(topic: string, on: (value: unknown) => void): () => void }) {
  const mix = mixer();
  let time = 0;
  const stops = [link.subscribe('sim/stage', message => {
    const s = message as Value;
    if (typeof s?.elapsed_s !== 'number') return;
    time = s.elapsed_s;
    mix.clock(time, !!s.playing && !s.paused, Number(s.speed));
  })];
  for (const topic of ['crowd/laughter', 'crowd/mood', 'world/contact', 'comedy/sound', 'voice/said']) {
    stops.push(link.subscribe(topic, message => {
      const value = message as Value;
      if (value && typeof value === 'object') mix.sound({ topic, value,
        t: topic !== 'comedy/sound' && typeof value.t === 'number' ? value.t : time });
    }));
  }
  return () => { stops.forEach(off => off()); mix.dispose(); };
}

export function comedyReplay(cues: ComedyCue[], emit: (topic: string, value: Value) => void = () => {}) {
  const mix = mixer();
  const sorted = [...cues].sort((a, b) => a.t - b.t);
  let cursor = 0, last = -1, running = false, rate = 1;
  return {
    update(t: number, playing: boolean, speed: number) {
      const reset = last < 0 || t < last || !running || speed !== rate || t - last > Math.max(1, speed);
      mix.clock(t, playing, speed);
      if (reset) {
        cursor = 0;
        while (cursor < sorted.length && sorted[cursor].t < t - 8) cursor++;
        for (const topic of ['crowd/mood', 'light/drawn']) {
          const item = sorted.findLast(c => c.topic === topic && c.t <= t);
          if (item) { emit(topic, item.value); mix.sound(item); }
        }
      }
      while (cursor < sorted.length && sorted[cursor].t <= t) {
        const cue = sorted[cursor++];
        if (playing) mix.sound(cue);
        if (!reset || cue.t === t || (cue.topic === 'crowd/laughter' && cue.t + Number(cue.value.duration_s) > t))
          emit(cue.topic, cue.value);
      }
      last = t; running = playing; rate = speed;
    },
    dispose: mix.dispose,
  };
}
