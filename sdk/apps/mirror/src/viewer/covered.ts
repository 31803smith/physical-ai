// The room under the grid of rooms (#268): its sound waits while the grid covers it and plays on when the grid closes
// (Mirror moments, 18 Dec: "PAUSE the room's sound while the grid covers it"). Each of the room's sound makers hands its
// AudioContext here (the speaker's voices, the lamp's cues, a run's show); the browser's own voice and the room's films
// that were playing wait too.
const contexts = new Set<AudioContext>();
let covered = false;
let waiting = new Set<AudioContext>();   // (the ones the grid stopped, or that would have started under it: only these play on)
let stopped: HTMLMediaElement[] = [];

/** Whether the room is covered now: a sound maker doesn't wake its context then. */
export const isCovered = () => covered;

/** A room's AudioContext, kept quiet while the room is covered. */
export function hushed<T extends AudioContext>(context: T): T {
  contexts.add(context);
  context.addEventListener('statechange', () => { if (context.state === 'closed') { contexts.delete(context); waiting.delete(context); } });
  if (covered) { waiting.add(context); void context.suspend().catch(() => {}); }
  return context;
}

export function setCovered(on: boolean) {
  if (on === covered) return;
  covered = on;
  if (on) {
    waiting = new Set([...contexts].filter((context) => context.state === 'running'));
    waiting.forEach((context) => void context.suspend().catch(() => {}));
  } else {
    // (only what the grid stopped plays on: one the room had suspended itself stays as the room left it; Rooms on #273)
    waiting.forEach((context) => { if (context.state !== 'closed') void context.resume().catch(() => {}); });
    waiting = new Set();
  }
  if ('speechSynthesis' in window) { if (on) speechSynthesis.pause(); else speechSynthesis.resume(); }
  if (on) {
    stopped = [...document.querySelectorAll<HTMLMediaElement>('#main video, #main audio')].filter((media) => !media.paused && !media.muted);
    stopped.forEach((media) => media.pause());
  } else {
    stopped.forEach((media) => { if (media.isConnected) void media.play().catch(() => {}); });
    stopped = [];
  }
}
