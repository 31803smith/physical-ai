// Record and Share for a room on the page (mirror #14): the room's recorder (replay.ts) and its clip panel
// (clip.ts), as one React hook. The page draws two buttons from it:
//
//   const clips = useClips(room);                      // room: what <Room onReady> gives (Room.tsx), or null
//   <button disabled={!clips.ready} aria-pressed={clips.recording} onClick={clips.record}>{clips.label}</button>
//   <button onClick={clips.share}>Share</button>
//
// Record starts a clip of the room and stops it (by itself at 1:00); the clip panel then opens over the page, to trim it
// and Save or Share it. A moment's run is captured while it plays and waits on Share once it ends. Share
// opens that run's clip when there is one, else shares the page's link. Nothing leaves the computer unless the person
// shares it.
import { useEffect, useRef, useState } from 'react';
import { mountClip, type SaveClip } from './clip';
import type { Snapshot } from './clip-render';
import type { Run } from './clip-pick';
import { makeReplay, type RecordState } from './replay';
import type { Link, LinkState } from '../link';
import type { LiveLamp } from './lamp';

/** A room drawn on the page: its link to the robot and the lamp (<Room onReady>), what a clip's card says (name, room),
    and the room's id, where its tests' clips are kept (testclips.ts). */
export type RoomHandle = { link: Link; lamp: LiveLamp; name?: string; room?: string; id?: string; save?: SaveClip; onClip?: (id: string, snap: Snapshot, run: Run) => void };

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;

export function useClips(room: RoomHandle | null, back: () => HTMLElement | null = () => null) {
  const [state, setState] = useState<RecordState>({ ready: false, recording: false, seconds: 0, why: '' });
  const [offered, setOffered] = useState(false);
  type Replay = ReturnType<typeof makeReplay>;
  const parts = useRef<{ record: () => void; openOffer: () => boolean; recordRun: Replay['recordRun']; endRun: Replay['endRun'];
    overlay: Replay['overlay'] } | null>(null);
  // (while a run of the tests plays as a show, its tests are not offered one by one: the run is the clip)
  const quiet = useRef(false);
  const latest = useRef({ room, back });
  latest.current = { room, back };

  // (made again only for another link or lamp: a new object around the same room changes nothing)
  const link = room?.link, lamp = room?.lamp;
  useEffect(() => {
    if (!link || !lamp) return undefined;
    const about = () => ({ name: latest.current.room?.name || 'Lamp', room: latest.current.room?.room });
    // (While the panel is open and nothing records, the room stops drawing, so the clip renders at full speed: Mirror's own rest.)
    let open = false;
    const rest = () => { lamp.office.resting = open && !replay?.active(); lamp.office.busy = !!replay?.active(); };
    // (it says its state at once, before it is assigned: hence the ?.)
    let replay: ReturnType<typeof makeReplay> | undefined;
    replay = makeReplay(link, (now) => { setState(now); rest(); });
    // (the recorder hears the link open and close: Record waited for a change it was never told of, and stayed off for
    // good when the link opened after the recorder's first look, as on a reload; the first playtest, #49)
    const before = link.onState;
    const heard = (now: LinkState) => { before(now); replay?.restart(); };
    link.onState = heard;
    const panel = mountClip(about, (now) => { open = now; rest(); }, () => latest.current.back(), setOffered, room?.save);
    // (each moment's run offered as a clip, and, when it was one of the room's tests, its clip kept with the run: testclips.ts)
    replay.connect({
      show: panel.show,
      offer(snap, run) {
        if (!quiet.current) panel.offer(snap, run);
        const id = latest.current.room?.id;
        if (id) latest.current.room?.onClip?.(id, snap, run);
      },
    });
    lamp.office.afterDraw = replay.frame;
    parts.current = { record: replay.record, openOffer: panel.openOffer, recordRun: replay.recordRun, endRun: replay.endRun, overlay: replay.overlay };
    return () => {
      if (link.onState === heard) link.onState = before;
      if (lamp.office.afterDraw === replay.frame) lamp.office.afterDraw = undefined;
      lamp.office.resting = lamp.office.busy = false;
      replay.dispose();
      panel.remove();
      parts.current = null;
      setOffered(false);
      setState({ ready: false, recording: false, seconds: 0, why: '' });
    };
  }, [link, lamp]);

  const share = async () => {
    if (parts.current?.openOffer()) return;
    const url = location.href;
    try {
      if (navigator.share) await navigator.share({ url, title: document.title });
      else await navigator.clipboard.writeText(url);
    } catch { /* closed, or not allowed: nothing to say */ }
  };
  return {
    ...state,
    /** Whether a moment's run waits to be clipped: Share opens it. */
    offered,
    label: state.recording ? `■ Stop ${clock(state.seconds)}` : '● Record',
    record: () => parts.current?.record(),
    share,
    /** For a run of the room's tests as a show (runshow/): Record from Let's go to the result, false when it cannot
        start or a Record is going already; the tests are not offered one by one while it plays. */
    recordRun: () => { quiet.current = true; return parts.current?.recordRun() ?? false; },
    /** The run's result has been shown: its recording stops, and its clip waits on Share (the run's last minute), #162. */
    endRun: () => { quiet.current = false; parts.current?.endRun(); },
    /** The run is over without its Record (none was started): offers come back. */
    quietOff: () => { quiet.current = false; },
    /** What to paint over each recorded picture, or nothing. */
    overlay: (paint?: (ctx: CanvasRenderingContext2D, wide: number, high: number) => void) => parts.current?.overlay(paint),
  };
}
