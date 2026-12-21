import {roomBytes} from '../../rooms/bytes';
import {type Room} from './index';

// A step completes when its promise resolves. Cached steps finish immediately.
export async function prepare(room: Room, report: (percent: number) => void, background = false) {
  if (!room.load) return;
  let done = 0;
  const assets = room.folder ? [] : room.procedural ? ['hdr'] : ['glb','hdr'];
  const complete = () => report(Math.round(++done * 60 / (assets.length + 1)));
  const code = room.load().then(module => { complete(); return module; });
  const priority = background ? 'low' : 'high';
  const files = assets.map(ext => roomBytes('rooms/' + room.id + '.' + ext, priority).then(complete));
  await Promise.all([code, ...files]);
  return code;
}

/** How a room's loading goes, for whoever shows it (Room.tsx): a room and how far, or done (failed or not). */
export type RoomLoading = { room: Room; percent: number } | { done: true; failed: boolean };
const listeners = new Set<(now: RoomLoading) => void>();
let loading: Room | null = null;
export function onRoomLoading(listener: (now: RoomLoading) => void) { listeners.add(listener); return () => { listeners.delete(listener); }; }
const tell = (now: RoomLoading) => { for (const listener of listeners) listener(now); };

export function transition(room: Room) {
  loading = room;
  const update = (percent: number) => { if (loading === room) tell({ room, percent }); };
  update(0);
  return update;
}

export function finishRoom(failed = false) {
  loading = null;
  tell({ done: true, failed });
}
