import type { LiveLamp } from './lamp';
import { connectClub } from './club';
import { bracket, drawBodies, type Physics } from './clubMotion';

export type Cue = { t: number; topic: string; value: Record<string, unknown> };

// Feed recorded events to the club's existing deck, light show and crowd.
// The room can finish loading after a seek. Retain the current state for it.
export function clubReplay(lamp: LiveLamp, soundtrack: Record<string, number[]> = {}, loose: ReadonlySet<string>, music: boolean) {
  type Handler = (message: unknown) => void;
  const listeners = new Map<string, Set<Handler>>(), retained = new Map<string, unknown>();
  const link = {
    subscribe(topic: string, on: Handler) {
      const handlers = listeners.get(topic) ?? new Set<Handler>();
      handlers.add(on);
      listeners.set(topic, handlers);
      if (retained.has(topic)) on(retained.get(topic));
      return () => { handlers.delete(on); };
    },
  };
  function emit(topic: string, value: unknown) {
    retained.set(topic, value);
    listeners.get(topic)?.forEach(on => on(value));
  }
  const close = music ? connectClub({ lamp, link }) : () => {};
  emit('sim/facts', { crate: Object.entries(soundtrack).map(([title, energy]) => ({ title, energy })) });
  let last: Cue[] | undefined, tracks: Cue[] = [], volume: Cue[] = [], energy: Cue[] = [];
  let song: Cue | undefined, level: Cue | undefined, crowd: Cue | undefined;
  let previous = -1, objects: Physics[] = [];
  lamp.office.clubFrame = root => drawBodies(root, objects, previous, loose);
  return {
    emit,
    listen: () => lamp.office.listen(link.subscribe),
    update(time: number, playing: boolean, speed: number, physics: Physics[], cues: Cue[]) {
      objects = physics;
      if (cues !== last) {
        tracks = cues.filter(c => c.topic === 'music/now');
        volume = cues.filter(c => c.topic === 'music/volume');
        energy = cues.filter(c => c.topic === 'crowd/energy');
        last = cues;
      }
      if (time < previous) emit('sim/stage', { playing: false, elapsed_s: time });
      const reset = previous < 0 || time < previous;
      previous = time;
      emit('sim/stage', { playing: true, paused: !playing, speed, elapsed_s: time });
      const at = (rows: Cue[]) => {
        const item = bracket(rows, time).a;
        return item && item.t <= time ? item : undefined;
      };
      const next = at(tracks), gain = at(volume), people = at(energy);
      if (reset || song !== next) {
        song = next;
        const value = song?.value;
        emit('music/now', value ? { ...value, started_s: value.started_s ?? song!.t - Number(value.position_s ?? 0) } : { state: 'stopped' });
      }
      if (reset || level !== gain) emit('music/volume', (level = gain)?.value ?? { level: 'normal' });
      if (crowd !== people) emit('crowd/energy', (crowd = people)?.value ?? { level: .62 });
    },
    dispose() { lamp.office.clubFrame = undefined; lamp.office.listen(); close(); },
  };
}
