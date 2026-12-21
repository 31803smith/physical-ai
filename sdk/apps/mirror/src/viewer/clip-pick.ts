// Which part of a recording a clip starts with, and how its trim handles move.
// All times are WebCodecs microseconds on the replay's performance clock.
export type Span = { start: number; end: number };
/** One moment run seen on sim/stage: from its first playing update to its last. */
export type Run = { id: string; title: string; start: number; end?: number; met: number; total: number };
/** A caption line as it stood at time t. Later lines replace it. */
export type Cue = { t: number; text: string; who: 'robot' | 'person' | 'action' };   // (action: something the lamp did, actions.ts)

export const MIN_US = 1_000_000;
const LEAD_US = 500_000, TAIL_US = 1_500_000;
export const CUE_US = 4_800_000;

/** A run's whole span, from just before its story to just after its result. */
export function runSpan(span: Span, run: Run): Span {
  return { start: Math.max(span.start, run.start - LEAD_US), end: Math.min(span.end, (run.end ?? span.end) + TAIL_US) };
}

/** When something happened in a Record: the robot moved, its light changed, or someone spoke (#61). */
export type Acted = { first: number; last: number };
const BEFORE_US = 500_000, AFTER_US = 1_000_000;

/** A Record's clip, trimmed to what happened in it: from just before the first thing to a second after the last
    (#61: "a clip is mostly waiting"); the whole of it when nothing happened, or when what happened fills it. */
export function actionSpan(span: Span, acted: Acted | undefined): Span {
  if (!acted) return span;
  const start = Math.max(span.start, Math.min(acted.first - BEFORE_US, span.end - MIN_US));
  return { start, end: Math.min(span.end, Math.max(acted.last + AFTER_US, start + MIN_US)) };
}

/** Move one handle, keeping at least MIN_US selected inside `span`. */
export function trim(span: Span, selected: Span, edge: 'start' | 'end', to: number): Span {
  const shortest = Math.min(MIN_US, span.end - span.start);
  if (edge === 'start') return { start: Math.max(span.start, Math.min(to, selected.end - shortest)), end: selected.end };
  return { start: selected.start, end: Math.min(span.end, Math.max(to, selected.start + shortest)) };
}

/** About how long a line takes to say, in seconds: 2.6 words a second, or six characters a second in a language
    written without spaces. */
export function saying(text: string) {
  const dense = (text.match(/[\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]/g) ?? []).length;
  return Math.max(1, text.split(/\s+/).filter(Boolean).length / 2.6 + dense / 6);
}

/** The caption showing at time t: the newest line, for a few seconds after it last changed, or for as long as it takes
    to say and a moment more (a receptionist's 30 words took 11 s and were gone at 4.8: #123). */
export function cueAt(cues: Cue[], t: number) {
  let lo = 0, hi = cues.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (cues[mid].t <= t) lo = mid + 1; else hi = mid;
  }
  const cue = cues[lo - 1];
  return cue && cue.text && t - cue.t < Math.max(CUE_US, (saying(cue.text) + 1.5) * 1e6) ? cue : undefined;
}
