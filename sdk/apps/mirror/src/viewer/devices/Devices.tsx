// Camera, Microphone and Speaker: the round glass switches at the top of the room, as Mirror's top bar had them. Each
// lends the person's own device to their robot while it is on (senses.ts), and the browser asks its own permission. A
// switch that is on is lit; one that failed says why, under the switches, until pressed again. Only This computer has
// them (the owner, 18 Dec: a simulated room has Sound alone): there `auto` turns all three on as the room's robot is
// reached, and `note` says under them what each is used for. Leaving the room lets go of all three.
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { useRoomLive } from '../panes/Pane';
import { senses, type Device, type Senses } from './senses';
import './devices.css';

const OFF: Senses = { camera: 'off', mic: 'off', speaker: 'off', why: '' };
const NAMES: Record<Device, string> = { camera: 'Camera', mic: 'Microphone', speaker: 'Speaker' };
const SAYS: Record<Device, string> = {
  camera: 'your webcam as your robot’s camera',
  mic: 'your microphone as your robot’s ears',
  speaker: 'what your robot says, out loud',
};
const ICONS: Record<Device, ReactNode> = {
  camera: <><rect x="2" y="6" width="13" height="12" rx="3" /><path d="M15 10l7-4v12l-7-4" /></>,
  mic: <><rect x="9" y="2" width="6" height="13" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v4M8 22h8" /></>,
  speaker: <path d="M3 9h4l6-5v16l-6-5H3zM16 8q4 4 0 8M19 5q7 7 0 14" />,
};

const NOTE_MS = 15000;

export function Devices({ className = '', style, auto = false, note }: { className?: string; style?: CSSProperties; auto?: boolean; note?: ReactNode }) {
  const live = useRoomLive();
  const link = live?.link;
  const [now, setNow] = useState<Senses>(OFF);
  const lent = useRef<ReturnType<typeof senses> | null>(null);
  // (the note says what is used as the room opens, then fades: on a phone it would cover the robot; the lit switches stay)
  const [noted, setNoted] = useState(true);
  useEffect(() => { const gone = window.setTimeout(() => setNoted(false), NOTE_MS); return () => window.clearTimeout(gone); }, []);
  useEffect(() => {
    if (!link) return undefined;
    const one = senses(link, setNow);
    lent.current = one;
    if (auto) for (const device of ['camera', 'mic', 'speaker'] as const) one.toggle(device);   // (the browser asks for the camera and microphone now)
    const leave = () => one.dispose();
    window.addEventListener('pagehide', leave);
    return () => { window.removeEventListener('pagehide', leave); one.dispose(); lent.current = null; setNow(OFF); };
  }, [link, auto]);

  return (
    <div className={`pg-devices ${className}`} style={style}>
      <div className="pg-devices-row" role="group" aria-label="Your devices">
        {(['camera', 'mic', 'speaker'] as const).map((device) => {
          const state = now[device];
          const on = state === 'on' || state === 'asking';
          return (
            <button key={device} type="button" className="pg-device" data-device={device} data-state={state}
              aria-pressed={on} aria-label={NAMES[device]} disabled={!link}
              title={`${NAMES[device]}: ${on ? 'on' : 'off'}. ${on ? 'Press to stop lending' : 'Press to lend'} ${SAYS[device]}.`}
              onClick={() => lent.current?.toggle(device)}>
              <svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[device]}</svg>
            </button>
          );
        })}
      </div>
      {now.why ? <p className="pg-devices-why" role="status">{now.why}</p> : note && noted && <p className="pg-devices-why pg-devices-note" role="status" onClick={() => setNoted(false)}>{note}</p>}
    </div>
  );
}
