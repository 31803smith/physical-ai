// What the lamp's program does, shown where it happens (actions.ts): a small dark-glass bubble over the person it
// concerns ("📱 Photo from Lamp" over Mia and over Leo), else over the lamp ("🔑 New key card" at the desk), for a few
// seconds, following them as they move. One whose person is out of sight (off the picture, or under a panel: `insets`)
// goes over the lamp, in its whole line ("📱 Lamp sent the photo to Mia"). `caption`: the line at the room's foot too,
// while no run plays (nothing but the pill is over the room then: RunShow).
import { useEffect, useRef, useState } from 'react';
import { reachy } from './reachy';
import type { RoomReady } from './Room';
import { watchActions, type Action } from './actions';
import './actions.css';

const LIFE_MS = 4500;          // (how long a bubble and its caption stay: long enough to read twice)
const STACK_PX = 40;           // (two bubbles over one person: the newer one above)

const HIDDEN = { visibility: 'hidden' } as const;

type Shown = { key: number; action: Action; at: string | null; born: number };

type Insets = { left?: number; right?: number; top?: number; bottom?: number };

export function ActionBubbles({ ready, caption = true, insets = {} }: { ready: RoomReady | null; caption?: boolean; insets?: Insets }) {
  const [shown, setShown] = useState<Shown[]>([]);
  const box = useRef<HTMLDivElement>(null);
  const bubbles = useRef(new Map<number, HTMLDivElement>());

  useEffect(() => {
    if (!ready) return undefined;
    let key = 0;
    const stop = watchActions(ready.link, (action) => {
      // A simulator reused after FILAMENT can retain the last deck cue.
      if (reachy) {
        const label = (text: string) => text.replace(/^Lamp\b/, 'Reachy Mini').replace(/ from Lamp$/, ' from Reachy Mini');
        action = { ...action, short: label(action.short), line: label(action.line) };
      }
      const born = performance.now();
      const added = (action.who.length ? action.who : [null]).map((at) => ({ key: ++key, action, at, born }));
      // (the same thing again while its bubble is up, a program that says it twice: one bubble, up a little longer)
      const same = (one: Shown) => added.some((two) => two.at === one.at && two.action.line === one.action.line);
      setShown((now) => [...now.filter((one) => born - one.born < LIFE_MS && !same(one)), ...added].slice(-8));
    });
    const sweep = window.setInterval(() => setShown((now) => {
      const kept = now.filter((one) => performance.now() - one.born < LIFE_MS);
      return kept.length === now.length ? now : kept;
    }), 250);
    return () => { stop(); window.clearInterval(sweep); setShown([]); };
  }, [ready]);

  // (each bubble follows its person, or the lamp, every frame, without React: only its transform changes)
  useEffect(() => {
    if (!ready || !shown.length) return undefined;
    let frame = 0;
    const place = () => {
      const mine = box.current?.getBoundingClientRect();
      const stacked = new Map<string, number>();
      for (const one of [...shown].reverse()) {
        const bubble = bubbles.current.get(one.key);
        if (!bubble || !mine) continue;
        const seen = (at: string | null) => {
          const spot = ready.lamp.office.screenOf(at);
          const open = spot && spot.x > mine.left + (insets.left ?? 0) + 40 && spot.x < mine.right - (insets.right ?? 0) - 40
            && spot.y > mine.top + (insets.top ?? 0) + 48 && spot.y < mine.bottom - (insets.bottom ?? 0);
          return open ? spot : null;
        };
        const own = one.at ? seen(one.at) : null, spot = own ?? seen(null) ?? ready.lamp.office.screenOf(null);
        bubble.dataset.far = one.at && !own ? '1' : '';   // (over the lamp for want of its person: its whole line)
        const over = own ? one.at ?? '' : '';   // (and stacked with the lamp's)
        const above = stacked.get(over) ?? 0;
        stacked.set(over, above + 1);
        bubble.style.visibility = spot ? 'visible' : 'hidden';   // (hidden until placed, and while its person is off the picture)
        if (!spot) continue;
        // (a stack too tall for the room above its person grows down from the room's top instead: every one stays readable)
        const top = mine.top + (insets.top ?? 0) + 8, high = bubble.offsetHeight || 34;
        const y = spot.y - above * STACK_PX - high < top ? top + high + above * STACK_PX : spot.y - above * STACK_PX;
        bubble.style.transform = `translate(${Math.round(spot.x - mine.left)}px, ${Math.round(y - mine.top)}px) translate(-50%, -100%)`;
      }
      frame = requestAnimationFrame(place);
    };
    place();
    return () => cancelAnimationFrame(frame);
  }, [ready, shown, insets.left, insets.right, insets.top, insets.bottom]);

  const newest = shown.length ? shown[shown.length - 1].action : null;
  return (
    <div ref={box} className="pg-actions">
      {shown.map((one) => (
        <div key={one.key} className="pg-action" aria-hidden="true" style={HIDDEN} ref={(node) => { if (node) bubbles.current.set(one.key, node); else bubbles.current.delete(one.key); }}>
          <span aria-hidden="true">{one.action.icon}</span> <span className="pg-action-near">{one.action.short}</span><span className="pg-action-far">{one.action.line}</span>
        </div>
      ))}
      {/* (read out either way; seen only while no run plays) */}
      <p className={caption && newest ? 'pg-action-caption' : 'sr-only'} role="status">{newest ? `${newest.icon} ${newest.line}` : ''}</p>
    </div>
  );
}
