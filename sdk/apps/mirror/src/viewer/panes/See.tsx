import { reachy } from '../reachy';
// See: what the robot's camera sees (camera/jpeg, a base64 JPEG), read only while the pane is open. In a sim room that is
// the lamp's own view of the drawn room (eye.ts); the sim's test card (pai robot start without a camera) is never shown: until
// the lamp's view comes, a quiet line (the lead's first-timer pass, 18 Dec).

import { useEffect, useState } from 'react';
import { Pane, usePaneOpen, useRoomLive } from './Pane';
import { isTestPicture } from './simtopics';

const FRESH_S = 3;

function Camera({ lampOnly }: { lampOnly: boolean }) {
  const live = useRoomLive(), open = usePaneOpen();
  const [picture, setPicture] = useState<{ src: string; at: number } | null>(null);
  const [now, setNow] = useState(() => performance.now());
  useEffect(() => {
    if (!live || !open) return;
    let newest: { src: string; at: number } | null = null;
    const eye = lampOnly ? live.eye : undefined;
    const stop = eye ? undefined : live.link.subscribe('camera/jpeg', (message) => {
      const image = message as { format?: unknown; data?: unknown; frame_id?: unknown };
      if (typeof image?.data !== 'string' || (lampOnly && image.frame_id !== 'lamp')) return;
      const card = isTestPicture(image.data);
      if (card) return;                                 // (the sim's test card: never shown)
      newest = { src: `data:image/${typeof image.format === 'string' ? image.format : 'jpeg'};base64,${image.data}`, at: performance.now() };
    });
    // (drawn at most five times a second, however fast the frames come)
    const draw = window.setInterval(() => {
      if (eye) setPicture(eye.frame ?? null);
      else if (newest) { setPicture(newest); newest = null; }
      setNow(performance.now());
    }, 200);
    return () => { stop?.(); window.clearInterval(draw); setPicture(null); };
  }, [live, open, lampOnly]);

  const busy = lampOnly && live?.eye?.busy;
  const quiet = picture ? (now - picture.at) / 1000 : Infinity;
  return (
    <div className="pg-see">
      {busy ? <p className="muted">Another tab is using the robot’s camera. Close that tab to see the view here.</p> : picture
        ? <img className={quiet > FRESH_S ? 'is-stale' : ''} src={picture.src} alt="What your robot's camera sees" />
        : <p className="muted">{live ? (reachy ? 'Opening Reachy Mini’s camera…' : 'Opening the lamp\'s eye…') : 'Waiting for your robot…'}</p>}
      {!busy && picture && quiet > FRESH_S && <span className="pg-chip">No picture for {Math.round(quiet)} s</span>}
    </div>
  );
}

export function See({ lampOnly = false }: { lampOnly?: boolean }) {
  return <Pane id="see" title="See"><Camera lampOnly={lampOnly} /></Pane>;
}
