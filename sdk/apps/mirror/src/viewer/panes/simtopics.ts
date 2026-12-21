// What the panes over the room read from the sim (Mirror's sdk/apps/mirror main.ts, as React hooks): a topic while a
// pane wants it, the lines heard and said as they come (words still coming replace the line they continue), and the
// light the lamp shows in words.

import { useEffect, useRef, useState } from 'react';
import type { Link } from '../../link';

/** Reads `topic` on `link` while `on`, calling `read` with each message (the newest `read`, without subscribing again). */
export function useTopic(link: Link | undefined, topic: string, read: (message: unknown) => void, on = true) {
  const latest = useRef(read);
  latest.current = read;
  useEffect(() => {
    if (!link || !on) return;
    return link.subscribe(topic, (message) => latest.current(message));
  }, [link, topic, on]);
}

export type Line = { id: number; text: string; finished: boolean; request?: number };
const MOST_LINES = 40;

/** The lines on a speech topic (voice/heard, voice/said: pai_msgs/Speech), newest last. */
export function useSpeech(link: Link | undefined, topic: string, on = true): Line[] {
  const [lines, setLines] = useState<Line[]>([]);
  const next = useRef(0);
  useTopic(link, topic, (message) => {
    const speech = message as { text?: unknown; finished?: unknown; request?: unknown };
    if (typeof speech?.text !== 'string') return;
    const text = speech.text, finished = speech.finished !== false;
    const request = typeof speech.request === 'number' ? speech.request : undefined;
    setLines((now) => {
      const at = now.findLastIndex((line) => !line.finished && line.request === request);
      if (at >= 0) return now.map((line, i) => (i === at ? { ...line, text, finished } : line));
      return [...now, { id: next.current++, text, finished, request }].slice(-MOST_LINES);
    });
  }, on);
  return lines;
}

/** The simulated lamp's test card (pai robot start without a webcam) carries the JPEG comment "simulated camera" up front. */
export const isTestPicture = (data: string): boolean => {
  try { return atob(data.slice(0, 64)).includes('simulated camera'); } catch { return false; }
};

/** Seconds a light is the lamp's own after it was said (Mirror's fresh.ts LIGHT_LASTS_MS). */
export const LIGHT_LASTS_S = 3;
export const TINT_CSS: Record<string, string> = {
  yellow: '#ffcc00', red: '#ff2a2a', green: '#1fff3a', blue: '#2f6bff', cyan: '#00e5ff', purple: '#a000ff', orange: '#ff6a00',
  pink: '#ff5a8a', white: '#fff0dc', warm: '#ff9a1f',
};
export type Light = { on: boolean; colour: string; level: number };

/** `value` as a light, if it is one (crates/msgs Light::check): `on` true or false, one of the ten colours, a level 1 to 5. */
export function lightOf(value: unknown): Light | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const { on, colour, level } = value as Record<string, unknown>;
  if (typeof on !== 'boolean' || typeof colour !== 'string' || !(colour in TINT_CSS)) return null;
  if (typeof level !== 'number' || !Number.isInteger(level) || level < 1 || level > 5) return null;
  return { on, colour, level };
}

export const lightWords = (light: Light) => (light.on ? `${light.colour} · ${light.level}` : `off (${light.colour})`);

/** The light the lamp shows: what its ring drew (light/drawn) while that is fresh, else the person's light (light/state). */
export function useLight(link: Link | undefined): { light: Light; drawn: boolean; stale: boolean } | null {
  const said = useRef<{ drawn?: { light: Light; at: number }; state?: { light: Light; at: number } }>({});
  const [now, setNow] = useState<{ light: Light; drawn: boolean; stale: boolean } | null>(null);
  const shown = useRef('');
  const show = () => {
    const at = performance.now() / 1000, { drawn, state } = said.current;
    const fresh = (one?: { at: number }) => !!one && at - one.at < LIGHT_LASTS_S;
    const pick = fresh(drawn) ? { ...drawn!, drawn: true } : state ? { ...state, drawn: false } : drawn ? { ...drawn, drawn: true } : null;
    const next = pick && { light: pick.light, drawn: pick.drawn, stale: !fresh(pick) };
    const key = JSON.stringify(next);
    if (key !== shown.current) { shown.current = key; setNow(next); }
  };
  useTopic(link, 'light/drawn', (message) => { const light = lightOf(message); if (light) { said.current.drawn = { light, at: performance.now() / 1000 }; show(); } });
  useTopic(link, 'light/state', (message) => { const light = lightOf(message); if (light) { said.current.state = { light, at: performance.now() / 1000 }; show(); } });
  useEffect(() => { const tick = window.setInterval(show, 500); return () => window.clearInterval(tick); }, []);
  return now;
}
