import { reachy, motors } from '../reachy';
// Body: the light the lamp shows (in the title, as a chip, folded or not) and where each joint is, in degrees
// (body/joint_states, as the drawn lamp reads them: RoomReady.lamp).

import { useEffect, useState } from 'react';
import { profile } from '../profile';
import { Pane, usePaneOpen, useRoomLive } from './Pane';
import { TINT_CSS, lightWords, useLight } from './simtopics';

function LightChip() {
  const live = useRoomLive();
  const shown = useLight(live?.link);
  if (!shown) return <span className="pg-chip pg-light"><i />light not heard yet</span>;
  const { light, drawn, stale } = shown;
  return (
    <span className={`pg-chip pg-light${stale ? ' is-stale' : ''}`}
          title={(drawn ? 'What the ring draws (light/drawn)' : "The person's light (light/state)") + (stale ? ': not said lately' : '')}>
      <i style={{ background: light.on ? TINT_CSS[light.colour] : 'transparent' }} />
      {lightWords(light)}
    </span>
  );
}

function Joints() {
  const live = useRoomLive(), open = usePaneOpen();
  const [pose, setPose] = useState<number[] | null>(null);
  const [age, setAge] = useState(Infinity);
  useEffect(() => {
    if (!live || !open) return;
    const read = () => { const now = live.lamp.age(); setAge(now); setPose(Number.isFinite(now) ? live.lamp.said() : null); };
    read();
    const tick = window.setInterval(read, 200);
    return () => window.clearInterval(tick);
  }, [live, open]);
  return (
    <>
      <dl className="pg-joints">
        {(reachy ? motors : profile.joints).map((name, i) => (
          <div key={name}><dt>{name}</dt><dd>{pose ? `${pose[i].toFixed(1)}°` : '–'}</dd></div>
        ))}
      </dl>
      <p className="fine">{!live ? 'Waiting for your robot…' : !Number.isFinite(age) ? 'Waiting for its joints…' : age < 1 ? 'Live' : `No joint states for ${Math.round(age)} s`}</p>
    </>
  );
}

export function Body() {
  return <Pane id="body" title="Body" open={false} extra={reachy ? <span className="pg-chip">Reachy Mini</span> : <LightChip />}><Joints /></Pane>;
}
