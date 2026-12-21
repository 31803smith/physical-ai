// A pane floating over the room (the mirror's Mirror): a glass card that folds to its title, as Mirror's panes did
// (See, Hear, Say, Body, Touch, Feel, Topics, Publish and Call, Customize) and humanoid's floating panels look.
// Each pane reads the sim through the room's link (RoomLive); which are folded is kept on this browser.

import { createContext, useContext, useState, type ReactNode } from 'react';
import type { RoomReady } from '../Room';

/** The room's link and robot, once there (null before): what a pane reads and drives. */
export const RoomLive = createContext<RoomReady | null>(null);
export const useRoomLive = () => useContext(RoomLive);
/** Whether the pane around is open: a pane reads its heavier topics (the camera) only while it shows them. */
const PaneOpen = createContext(true);
export const usePaneOpen = () => useContext(PaneOpen);

const KEY = 'mirror.panes.3';   // (.3: everyone starts again with See, the lamp's camera, open: the owner, 18 Dec)
const folded = (): Record<string, boolean> => { try { return JSON.parse(localStorage.getItem(KEY) || '{}'); } catch { return {}; } };

export function Pane({ id, title, extra, open: openFirst = true, children }: {
  id: string; title: string; extra?: ReactNode; open?: boolean; children: ReactNode;
}) {
  const [open, setOpen] = useState(() => folded()[id] === undefined ? openFirst : !folded()[id]);
  const toggle = (now: boolean) => {
    setOpen(now);
    try { localStorage.setItem(KEY, JSON.stringify({ ...folded(), [id]: !now })); } catch { /* this visit only */ }
  };
  return (
    <details className="pg-pane" open={open} onToggle={(event) => { const now = (event.currentTarget as HTMLDetailsElement).open; if (now !== open) toggle(now); }}>
      <summary><span>{title}</span>{extra}</summary>
      <div className="pg-pane-body"><PaneOpen.Provider value={open}>{children}</PaneOpen.Provider></div>
    </details>
  );
}
