// Feel: the robot's air sensor (air/state): CO₂, PM2.5, temperature and humidity, as Mirror's Feel pane shows them.

import { Pane, useRoomLive } from './Pane';
import './panes.css';
import { airReadings } from './readings';
import { useTopic } from './useLink';

export function Feel() {
  const link = useRoomLive()?.link;
  const rows = useTopic<[string, string][] | null>(link, 'air/state', airReadings, null);
  return (
    <Pane id="feel" title="Feel" open={false}>
      <dl className="pg-readings">
        {rows === null ? <dt>Waiting for air readings</dt>
          : rows.length === 0 ? <dt>No air readings</dt>
          : rows.map(([name, value]) => [<dt key={name + 'n'}>{name}</dt>, <dd key={name + 'v'}>{value}</dd>])}
      </dl>
    </Pane>
  );
}
