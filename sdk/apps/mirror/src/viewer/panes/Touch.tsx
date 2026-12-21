// Touch: what the robot's touch pads feel, as Mirror's Touch pane shows it (controls/touch and controls/pet).

import { useEffect, useState } from 'react';
import { Pane, useRoomLive } from './Pane';
import './panes.css';
import { touchReading } from './readings';

export function Touch() {
  const link = useRoomLive()?.link;
  const [line, setLine] = useState('Waiting for a touch');
  useEffect(() => {
    if (!link) return;
    let pad = '';
    const stops = [
      link.subscribe('controls/touch', (message) => { pad = touchReading(message); setLine(pad); }),
      // (a pet comes after the pads it stroked: said with them, as Mirror does)
      link.subscribe('controls/pet', () => { setLine(pad ? pad + ' · Pet' : 'Pet detected'); pad = ''; }),
    ];
    return () => stops.forEach((stop) => stop());
  }, [link]);
  return (
    <Pane id="touch" title="Touch" open={false}>
      <p className="pg-reading" aria-live="polite">{line}</p>
    </Pane>
  );
}
