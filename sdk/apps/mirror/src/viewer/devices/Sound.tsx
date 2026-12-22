// Sound, one switch in the top bar beside Record (the owner, 18 Dec, on the camera, microphone and speaker pill over a
// simulated room: "this is confusing. What are these for in these simulated environments?"). The lamp sees the 3D room
// (See) and is talked to from Hear, so a simulated room keeps only the speaker: the lamp's words and the guests' lines
// out loud (senses.ts's speaker). On by default (the owner: "I don't hear the conversation when I run my program"): a
// browser plays nothing before the person's first press or key on the page, so it starts then (Let's go, a tile, the
// chat, anything); pressing Sound turns it off, and the choice is kept on this browser. The full trio of switches
// (Devices.tsx) is for a live room on this computer's own camera and microphone.
import { useEffect, useRef, useState } from 'react';
import { useRoomLive } from '../panes/Pane';
import { senses, type DeviceState } from './senses';
import './devices.css';

const KEPT = 'pg-sound';
const kept = () => { try { return localStorage.getItem(KEPT) !== 'off'; } catch { return true; } };
const keep = (on: boolean) => { try { localStorage.setItem(KEPT, on ? 'on' : 'off'); } catch { /* private mode: this visit only */ } window.dispatchEvent(new Event('pg-sound')); };   // (the person's song follows it: play/crate.tsx)
type Activation = { userActivation?: { hasBeenActive: boolean } };
const pressedYet = () => !!(navigator as Navigator & Activation).userActivation?.hasBeenActive;

export function SoundButton({ prompt = false, lampOnly = false, playback = false }: { prompt?: boolean; lampOnly?: boolean; playback?: boolean } = {}) {
  const link = useRoomLive()?.link;
  const [wanted, setWanted] = useState(kept);
  const [unlocked, setUnlocked] = useState(pressedYet);
  const [state, setState] = useState<DeviceState>('off');
  const lent = useRef<ReturnType<typeof senses> | null>(null);

  // (the browser lets a page play sound from its first press or key on: until then Sound waits, shown on)
  useEffect(() => {
    if (unlocked) return undefined;
    const now = (event: Event) => {
      if (prompt && event.target instanceof Element && event.target.closest('.pg-sound')) return;
      setUnlocked(true);
    };
    window.addEventListener('pointerdown', now, true);
    window.addEventListener('keydown', now, true);
    return () => { window.removeEventListener('pointerdown', now, true); window.removeEventListener('keydown', now, true); };
  }, [unlocked, prompt]);

  useEffect(() => {
    if (!link) return undefined;
    const one = senses(link, (now) => setState(now.speaker), lampOnly);
    lent.current = one;
    const leave = () => one.dispose();
    window.addEventListener('pagehide', leave);
    return () => { window.removeEventListener('pagehide', leave); one.dispose(); lent.current = null; setState('off'); };
  }, [link, lampOnly]);

  // (the speaker follows the choice, once the page may play sound)
  useEffect(() => {
    const one = lent.current;
    if (!one) return;
    const playing = state === 'on' || state === 'asking';
    if (wanted && unlocked && !playing) one.toggle('speaker');
    if (!wanted && playing) one.toggle('speaker');
  }, [wanted, unlocked, state, link]);

  const waiting = prompt && !unlocked;
  const press = () => {
    const next = waiting || !wanted;
    setUnlocked(true);
    keep(next);
    setWanted(next);
  };
  return (
    <button type="button" className="pg-sound" aria-pressed={wanted && !waiting} disabled={!link && !playback} onClick={press}
      aria-label="Sound" title={waiting ? 'Enable sound' : wanted ? 'Sound on' : 'Sound off'}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M3 9h4l6-5v16l-6-5H3z" />
        {wanted ? <path d="M16 8q4 4 0 8M19 5q7 7 0 14" /> : <path d="M16.5 9.5l5 5M21.5 9.5l-5 5" />}
      </svg>
      <span>{waiting ? 'Enable sound' : 'Sound'}</span>
    </button>
  );
}
