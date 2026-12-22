import { comedyReplay } from './comedy';
import { SoundButton } from './devices/Sound';
import { reachy, type Frames } from './reachy';
import { useEffect, useMemo, useRef, useState } from 'react';
import { roomOf } from './rooms';
import { Room } from './Room';
import type { LiveLamp } from './lamp';
import { clubReplay, type Cue } from './clubReplay';
import { jointsAt, type Physics } from './clubMotion';
import './local-replay.css';

type At = { t: number };
type Run = {
  run: number; variation: number; seconds: number; status: string; place?: unknown; joints?: string[];
  soundtrack?: Record<string, number[]>;
  physics?: Physics[]; show?: Cue[];
  poses: (At & Frames & { position: number[] })[];
  cast: (At & { people: unknown[] })[];
  light: (At & { on: boolean; colour: string; level: number })[];
  said: (At & { who: string; text: string })[];
  actions: (At & { topic: string; value: unknown })[];
  moves: (At & { body: string })[];
};

function clock(t: number) {
  return Math.floor(t / 60) + ':' + String(Math.floor(t % 60)).padStart(2, '0');
}

// Each channel has its own sparse samples. A seek needs no previous playback.
function lastAt<T extends At>(items: T[], time: number): T | undefined {
  let low = 0, high = items.length;
  while (low < high) {
    const mid = (low + high) >>> 1;
    if (items[mid].t <= time) low = mid + 1;
    else high = mid;
  }
  return items[low - 1];
}

export function LocalReplay({ room, label, token }: { room: string; label: string; token: string }) {
  const [run, setRun] = useState<Run>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!/^[a-f0-9]{32}$/.test(token)) { setFailed(true); return; }
    fetch('/' + token + '.json').then(r => r.json()).then(setRun).catch(() => setFailed(true));
  }, [token]);
  return run ? <Player room={room} label={label} run={run} /> :
    <p role="status">{failed ? 'Replay unavailable. Run pai env replay again.' : 'Opening recording…'}</p>;
}

function Player({ room, label, run }: { room: string; label: string; run: Run }) {
  const speaker = (name: string) => reachy && name === 'lamp' ? 'Reachy Mini' : name;
  const [lamp, setLamp] = useState<LiveLamp | null>(null);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const comedy = roomOf(room)?.comedy;
  const sound = useRef<ReturnType<typeof comedyReplay> | null>(null);
  const club = useRef<ReturnType<typeof clubReplay> | null>(null);
  useEffect(() => {
    const environment = roomOf(room);
    if (!lamp || !environment?.loose) return;
    club.current = clubReplay(lamp, run.soundtrack, environment.loose, !!environment.club);
    if (comedy) {
      club.current.listen();
      sound.current = comedyReplay([
        ...(run.show ?? []),
        ...run.light.map(value => ({ t: value.t, topic: 'light/drawn', value })),
        ...run.said.filter(e => e.who === 'lamp').map(e => ({
          t: e.t, topic: 'voice/said', value: { text: e.text, replay: true },
        })),
      ], club.current.emit);
    }
    return () => {
      sound.current?.dispose(); sound.current = null;
      club.current?.dispose(); club.current = null;
    };
  }, [lamp, room, run, comedy]);
  useEffect(() => {
    sound.current?.update(time, playing, speed);
    club.current?.update(time, playing, speed, run.physics ?? [], run.show ?? []);
  }, [lamp, time, playing, speed, run]);
  const eye = useRef<HTMLCanvasElement>(null);
  const current = useRef<HTMLButtonElement>(null);
  const { seconds } = run;
  const events = useMemo(() => [
    ...(run.show ?? []).filter(e => e.topic === 'world/contact').map(e => ({
      t: e.t, who: 'Contact', text: [e.value.a, e.value.event, e.value.b].join(' '), kind: 'action',
    })),
    ...(run.show ?? []).filter(e => e.topic === 'crowd/laughter').map(e => ({
      t: e.t, who: 'Crowd', text: e.value.kind === 'groan' ? 'Groans' : 'Laughter', kind: 'guest',
    })),
    ...run.said.map(e => ({ ...e, kind: e.who === 'lamp' ? 'lamp' : 'guest' })),
    ...run.actions.map(e => ({ t: e.t, who: e.topic, text: JSON.stringify(e.value), kind: 'action' })),
    ...run.moves.map(e => ({ t: e.t, who: 'Movement', text: e.body, kind: 'action' })),
    ...(reachy ? [] : run.light).map(e => ({ t: e.t, who: 'Light', text: e.on ? e.colour + ' · level ' + e.level : 'Off', kind: 'light' })),
  ].sort((a, b) => a.t - b.t), [run]);
  const active = lastAt(events, time);
  const line = lastAt(run.said, time);
  const light = lastAt(run.light, time);
  const seek = (t: number) => { setTime(Math.max(0, Math.min(seconds, t))); setPlaying(false); };

  useEffect(() => {
    const row = current.current, list = row?.parentElement;
    if (!row || !list) return;
    list.scrollTop += row.getBoundingClientRect().top - list.getBoundingClientRect().top
      - (list.clientHeight - row.offsetHeight) / 2;
  }, [active]);

  useEffect(() => {
    if (!playing) return;
    const start = performance.now(), from = time;
    let timer: number;
    const tick = () => {
      const next = from + (performance.now() - start) * speed / 1000;
      setTime(Math.min(seconds, next));
      if (next >= seconds) setPlaying(false);
      else timer = requestAnimationFrame(tick);
    };
    timer = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(timer);
  }, [playing, speed, seconds]);

  useEffect(() => {
    if (!lamp) return;
    lamp.office.people?.place({ place: run.place });
    // Use the same shade camera as live practice. No webcam or simulator connection.
    const timer = window.setInterval(() => {
      if (document.hidden || !eye.current) return;
      const frame = lamp.stage.see(480, 360);
      if (frame) eye.current.getContext('2d')?.putImageData(frame, 0, 0);
    }, 250);
    return () => clearInterval(timer);
  }, [lamp, run]);

  useEffect(() => {
    if (!lamp) return;
    const sample = roomOf(room)?.loose || reachy ? jointsAt(run.poses, time) : lastAt(run.poses, time);
    if (sample?.position) {
      lamp.joints({ name: run.joints, ...sample });
      lamp.stage.snapToTarget();
    }
    lamp.light(light ?? { on: false });
    const people = lamp.office.people;
    if (people) {
      people.follow({ replay: true, elapsed_s: time, people: lastAt(run.cast, time)?.people ?? [] });
      lamp.stage.company(people.spots());
    }
  }, [lamp, run, time, light]);

  return <section className="lr" aria-label="Practice replay">
    <header><strong>{label}</strong> Run {run.run} · Variation {run.variation} · {run.status}
      <span>Local replay</span>{comedy && <SoundButton playback prompt />}</header>
    <div className="lr-stage">
      <Room room={room} link={null} still onLamp={setLamp} roomy={roomOf(room)?.club ? 1.25 : 1.7} />
      {line && time - line.t < Math.max(3, line.text.length / 14) &&
        <p><b>{speaker(line.who)}</b> {line.text}</p>}
    </div>
    <aside>
      {run.cast.length && run.poses.length ? <figure>
        <canvas ref={eye} width="480" height="360" aria-label={reachy ? 'Reachy Mini camera' : 'Lamp camera'} />
        <figcaption>{reachy ? 'Reachy Mini' : 'Lamp'} camera · reconstructed</figcaption>
      </figure> : <p>This run predates motion capture. Guest positions, joint motion and camera are unavailable.</p>}
      <h2>Event log</h2>
      <div className="lr-log">
        {events.map((e, i) => <button key={i} ref={active === e ? current : null}
          aria-current={active === e} data-kind={e.kind} onClick={() => seek(e.t)}>
          <time>{clock(e.t)}</time><b>{speaker(e.who)}</b><span>{e.text}</span>
        </button>)}
      </div>
    </aside>
    <footer>
      <div className="lr-track">
        {events.map((e, i) => <i key={i} data-kind={e.kind} style={{ left: Math.min(100, 100 * e.t / seconds) + '%' }} />)}
        <input aria-label="Replay time" type="range" min="0" max={seconds} step="0.001" value={time}
          onChange={e => seek(e.currentTarget.valueAsNumber)} />
      </div>
      <div className="lr-controls">
        <button onClick={() => { if (time >= seconds) setTime(0); setPlaying(!playing); }}>
          {playing ? 'Pause' : time >= seconds ? 'Restart' : 'Play'}</button>
        <output>{clock(time)} / {clock(seconds)}</output>
        <button onClick={() => seek(time - 5)}>−5s</button>
        <button onClick={() => seek(time + 5)}>+5s</button>
        <select aria-label="Speed" value={speed} onChange={e => setSpeed(Number(e.target.value))}>
          {[0.25, 0.5, 1, 2, 4, 8].map(n => <option key={n} value={n}>{n}×</option>)}
        </select>
        <small>{time.toFixed(2)}s</small>
      </div>
    </footer>
  </section>;
}
