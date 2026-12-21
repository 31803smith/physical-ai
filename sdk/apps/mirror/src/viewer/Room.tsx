import { reachy } from './reachy';
// What floats over the room (panels, the chat) is the page's; `insets` keep the robot framed in what shows between.

import { useEffect, useRef, useState } from 'react';
import { Link, type LinkState } from '../link';
import { LiveMotion, type JointSample } from './clubMotion';
import { lampEye, type EyePreview } from './eye';
import type { LiveLamp } from './lamp';
import type { Room as Insets } from './lamp-school/stage';
import { practiceCast } from './practiceCast';
import { profile } from './profile';
import { HOME, roomOf } from './rooms';
import { onRoomLoading } from './rooms/transition';
import { painter } from '../customize/paint';
import { paintOf, ringOf, type LampLook } from './look';

export type RoomReady = { link: Link; lamp: LiveLamp; eye?: EyePreview; cast?: (message: unknown) => unknown };

const wsOf = (path: string) => `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${path}`;

const AWAY_MS = 8000;

/** The room the stage draws: This computer is Mirror's live studio (office.ts 'live'), any other its own room, else the
    morning office. */
export const LIVE_ROOM = 'this-computer';
const placeOf = (room: string) => room === LIVE_ROOM ? 'live' : roomOf(room) ? room : HOME;

export function Room({ room, practice = false, link, insets, connectRoom, onLamp, onReady, onAway, look = null, still = false, roomy = 1.35, className = '' }: {
  /** A room's id (rooms/index.ts), the sim's scene. */
  room: string;
  practice?: boolean;
  /** Where the sim is read, or null while it starts: the room shows, the robot waits. */
  link: string | null;
  insets?: Partial<Insets>;
  connectRoom?: (ready: RoomReady) => () => void;
  /** Also available to a replay with no simulator connection. */
  onLamp?: (lamp: LiveLamp | null) => void;
  /** The connected lamp and its link, cleared on disposal. */
  onReady?: (ready: RoomReady | null) => void;
  /** The sim out of reach for AWAY_MS, and again each AWAY_MS after while it stays so (#112: a backend restart
      ends every sim, and the link alone asks a sim that is no more for ever): the page starts it again in this room. */
  onAway?: () => void;
  /** The person's paint for the lamp (customize/look.ts); null for the factory shell. */
  look?: LampLook | null;
  /** How far the camera stands back from Mirror's own frame on a wide page (office.ts `roomy`), so more of the room
      shows around the panes and the chat; a tall page (a phone) keeps Mirror's frame, the lamp being small there already. */
  roomy?: number;
  /** No sim is asked for: the lamp stands still in the room, with no word about reaching it. */
  still?: boolean;
  className?: string;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const requestedPlace = useRef(placeOf(room));
  requestedPlace.current = placeOf(room);
  const lamp = useRef<LiveLamp | null>(null);
  const [failed, setFailed] = useState('');
  const [state, setState] = useState<LinkState['phase'] | 'starting'>('starting');
  const [loading, setLoading] = useState<{ picture: string; label: string; percent: number } | null>(null);
  useEffect(() => onRoomLoading(now => {
    if ('done' in now) {
      setLoading(null);
      if (now.failed) setFailed('Could not load the environment. Check its files and reload.');
    } else {
      setLoading({ picture: now.room.picture, label: now.room.label, percent: now.percent });
    }
  }), []);
  const ready = useRef(onReady);
  ready.current = onReady;
  const away = useRef(onAway);
  away.current = onAway;
  const open = state === 'open';
  useEffect(() => {
    if (still || !link || open) return undefined;
    let last = performance.now();                      // (away since: the link's tries, closed and connecting, all count)
    const timer = window.setInterval(() => {
      if (document.hidden || performance.now() - last < AWAY_MS) return;
      last = performance.now();
      away.current?.();
    }, 1000);
    return () => window.clearInterval(timer);
  }, [open, link, still]);
  // The shell's paint: a painter once the model is in, given the look whenever either changes.
  const paint = useRef<ReturnType<typeof painter> | null>(null);
  const looked = useRef(look);
  looked.current = look;
  const dress = () => {
    const now = looked.current;
    paint.current?.(now ? paintOf(now) : undefined);
    lamp.current?.matchRing(now ? ringOf(now) : undefined);
  };

  // The stage: made once a page, the room changed in place.
  useEffect(() => {
    const drawn = canvas.current!;
    let one: LiveLamp | null = null;
    try {
      one = profile.create(drawn, setFailed, (model) => { paint.current = painter(model, profile.skinSlots.shell); dress(); });
      one.office.headBone = reachy ? 'xl_330' : profile.head;
      one.stage.setPlace(placeOf(room));
      one.load(profile.model).catch((error: unknown) => setFailed(`The robot could not be drawn: ${error instanceof Error ? error.message : error}`));
      lamp.current = one;
    } catch (error) {
      const reason = error instanceof Error ? error.message : String(error);
      setFailed(/webgl/i.test(reason)
        ? 'WebGL 2 is unavailable. Enable hardware acceleration or run pai env test without the viewer.'
        : reason);
    }
    return () => { lamp.current = null; paint.current = null; one?.stage.dispose(); };
  }, []);

  useEffect(() => {
    onLamp?.(lamp.current);
    return () => onLamp?.(null);
  }, [onLamp]);

  useEffect(dress, [look?.skin, look?.color, look?.finish, look?.match]);

  useEffect(() => {
    const drawn = canvas.current!;
    const fit = () => {
      const wide = drawn.clientWidth / Math.max(1, drawn.clientHeight);
      if (lamp.current) lamp.current.office.roomy = 1 + (roomy - 1) * Math.min(1, Math.max(0, (wide - 0.8) / 0.6));
    };
    fit();
    const watch = new ResizeObserver(fit);
    watch.observe(drawn);
    return () => watch.disconnect();
  }, [roomy]);

  useEffect(() => {
    lamp.current?.stage.setPlace(placeOf(room));
  }, [room]);

  const { left = 0, right = 0, top = 0, bottom = 0 } = insets ?? {};
  useEffect(() => { lamp.current?.stage.setRoom({ left, right, top, bottom }); }, [left, right, top, bottom]);

  // The sim: its joints and its light, for as long as the room shows it.
  useEffect(() => {
    if (still || !link) { setState('starting'); return; }
    const physical = /^wss?:\/\//.test(link);
    const sim = new Link(physical ? link : wsOf(link));
    sim.onState = (now) => setState(now.phase);
    const loose = roomOf(requestedPlace.current)?.loose;
    const club = loose ? lamp.current : null;
    const motion = club ? new LiveMotion(loose) : null;
    let scene: unknown, stage: unknown;
    const cast = (message: unknown) => practice ? practiceCast(scene, message) : message;
    const showCast = () => {
      const one = lamp.current, people = one?.office.people;
      if (!one || !people || !stage) return;
      people.follow(cast(stage));
      one.stage.company(people.spots());
    };
    const stops = [
      sim.subscribe('body/joint_states', message => {
        const sample = message as JointSample;
        if (!motion || !Number.isFinite(sample?.t) || !Array.isArray(sample.position)) {
          lamp.current?.joints(message as object);
          return;
        }
        motion.pushJoints(sample);
      }),
      sim.subscribe('body/limits', (message) => lamp.current?.limits(message as object)),
      sim.subscribe('light/state', (message) => lamp.current?.light(message as object)),
      sim.subscribe('light/drawn', (message) => lamp.current?.light(message as object)),
    ];
    if (!physical) stops.push(
      // (the sim's people: who walks in, where they stand, whom they talk to: people.ts)
      sim.subscribe('sim/scene', (message) => {
        scene = message;
        lamp.current?.office.people?.place(message);
        if (practice) showCast();
      }),
      sim.subscribe('sim/stage', (message) => {
        stage = message;
        showCast();
        motion?.setSpeed((message as { speed: number })?.speed);
      }),
    );
    // (the lamp's camera: the room as it faces it, from the drawn room, for the sim's camera/jpeg: eye.ts)
    const current = lamp.current;
    const eye: EyePreview | undefined = club || practice ? { busy: false } : undefined;
    if (current && !physical) stops.push(lampEye(sim, current.stage, () => current.office.room === requestedPlace.current && (!practice || current.office.openingDone), eye));
    // (what the room itself reacts to: its music, its bell, its clock)
    const office = lamp.current?.office;
    if (office && club && motion) {
      club.stage.beforeMove = () => {
        const pose = motion.advance();
        if (!pose) return;
        club.joints(pose);
        club.stage.snapToTarget();
      };
      office.clubFrame = root => motion.draw(root);
      stops.push(sim.subscribe('world/poses', message => motion.pushBodies(message)));
      stops.push(() => { office.clubFrame = undefined; club.stage.beforeMove = undefined; });
    }
    if (connectRoom && current) stops.push(connectRoom({ link: sim, lamp: current }));
    else office?.listen((topic, on) => sim.subscribe(topic, on));
    stops.push(() => office?.listen());
    if (lamp.current) ready.current?.({ link: sim, lamp: lamp.current, eye, cast });
    return () => {
      ready.current?.(null);
      for (const stop of stops) stop();
      sim.close();
    };
  }, [link, still, connectRoom, practice]);

  const words = failed || (still ? '' : state === 'starting' ? 'Starting your robot…'
    : state === 'connecting' ? 'Reaching your robot…'
    : state !== 'open' ? 'Your robot is away. Trying again…'
    : '');   // (nothing once it is reached: a lamp standing still is not waiting for anything, the lead's first-timer pass)
  return (
    <div className={`pg-room ${className}`}>
      <canvas ref={canvas} className="pg-room-canvas" aria-label={`${roomOf(room)?.label ?? 'The room'}, with your robot in it`} />
      {!loading && <span className="pg-detail" role="status">Reduced detail</span>}
      {loading && (
        <div className="pg-room-loading" style={practice || reachy ? { background: '#10111a' } : undefined} aria-busy="true">
          {!practice && !reachy && <img src={loading.picture} alt="" />}
          <div className="pg-room-loading-bar"><span style={{ width: `${loading.percent}%` }} /></div>
          <p>{loading.label}</p>
        </div>
      )}
      {words && !loading && <p className={`pg-room-state${failed ? ' is-failed' : ''}`} role="status">{words}</p>}
    </div>
  );
}
