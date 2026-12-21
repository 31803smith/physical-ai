// Topics: every topic the sim has, its type, how often it comes and its newest value, as Mirror's Topics pane shows them.
// A row hears what comes for free (it overhears what other parts of the page read) and asks the link for its topic only
// while it is open. Values are drawn at most five times a second; the rest come and go unseen.

import { useEffect, useRef, useState } from 'react';
import type { Link } from '../../link';
import { Pane, useRoomLive } from './Pane';
import './panes.css';
import { shortened } from './readings';
import { clock, useLinkLists } from './useLink';

type Heard = { latest: unknown; bytes: number; count: number; times: number[]; last: number; stopHearing: () => void };
const WINDOW_MS = 3000;
const DRAW_EVERY_MS = 200;
const isSound = (schema: string) => /Audio$/.test(schema);

/** A topic's rate over the last few seconds, in words: "12.5 Hz", or how long ago it last said anything. */
function rateOf(heard: Heard | undefined): string {
  if (!heard?.count) return 'nothing yet';
  const now = performance.now();
  while (heard.times.length && now - heard.times[0] > WINDOW_MS) heard.times.shift();
  if (heard.times.length >= 2) {
    const span = Math.max(now - heard.times[0], 1000 / 50);
    const hz = ((heard.times.length - 1) * 1000) / Math.min(WINDOW_MS, span);
    return `${hz >= 10 ? hz.toFixed(0) : hz.toFixed(1)} Hz`;
  }
  const ago = (now - heard.last) / 1000;
  return ago < 60 ? `${ago.toFixed(0)} s ago` : `${Math.round(ago / 60)} min ago`;
}

function Row({ link, topic, schema, heard, open, onToggle }: {
  link: Link; topic: string; schema: string; heard: Heard | undefined; open: boolean; onToggle: () => void;
}) {
  const read = link.reading(topic);
  const refusal = read ? link.refusalOf(topic) : null;
  const closed = isSound(schema) ? 'sound blocks · open to read' : 'open to read';
  let rate = '–', preview = closed, body = '';
  if (refusal) {
    rate = 'refused';
    preview = `refused by the sim: ${refusal.why}${refusal.retryInMs ? ` · asked again in ${Math.ceil(refusal.retryInMs / 1000)} s` : ''}`;
  } else if (read) {
    rate = heard?.count ? rateOf(heard) : 'nothing yet';
    if (heard?.count) {
      const short = shortened(heard.latest);
      const line = typeof short === 'string' ? short : JSON.stringify(short);
      preview = line.length > 400 ? `${line.slice(0, 400)}…` : line;
      body = `${typeof short === 'string' ? short : JSON.stringify(short, null, 2)}\n\n${heard.bytes.toLocaleString('en')} bytes · ${clock()}`;
    } else preview = '';
  }
  return (
    <div className={`pg-topic${read ? '' : ' unread'}${refusal ? ' refused' : ''}`} role="listitem" data-topic={topic}>
      <button type="button" className="pg-topic-head" aria-label={topic} aria-expanded={open} onClick={onToggle}>
        <span className="pg-topic-names"><span className="pg-topic-name">{topic}</span><small>{schema}</small></span>
        <span className="pg-topic-rate">{rate}</span>
        <span className="pg-topic-preview" title={preview || undefined}>{preview}</span>
      </button>
      {open && <pre className="pg-json">{body || preview}</pre>}
    </div>
  );
}

export function Topics() {
  const link = useRoomLive()?.link;
  const { topics } = useLinkLists(link);
  const heard = useRef(new Map<string, Heard>());
  const reading = useRef(new Map<string, () => void>());
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [filter, setFilter] = useState('');
  const [, tick] = useState(0);

  // (every topic is overheard once: what comes on it whoever reads it)
  useEffect(() => {
    if (!link) return;
    for (const { topic } of topics) {
      if (heard.current.has(topic)) continue;
      const entry: Heard = { latest: undefined, bytes: 0, count: 0, times: [], last: 0, stopHearing: () => {} };
      entry.stopHearing = link.overhear(topic, (message, bytes) => {
        entry.latest = message;
        entry.bytes = bytes;
        entry.count += 1;
        entry.last = performance.now();
        entry.times.push(entry.last);
        if (entry.times.length > 400) entry.times.splice(0, entry.times.length - 400);
      });
      heard.current.set(topic, entry);
    }
  }, [link, topics]);
  // (a new link, or the pane leaving, lets every topic go)
  useEffect(() => {
    const heardNow = heard.current, readingNow = reading.current;
    return () => {
      for (const entry of heardNow.values()) entry.stopHearing();
      for (const stop of readingNow.values()) stop();
      heardNow.clear();
      readingNow.clear();
    };
  }, [link]);
  useEffect(() => {
    const timer = window.setInterval(() => { if (!document.hidden) tick((n) => n + 1); }, DRAW_EVERY_MS);
    return () => window.clearInterval(timer);
  }, []);

  const toggle = (topic: string) => {
    if (!link) return;
    const next = new Set(open);
    if (next.has(topic)) {
      next.delete(topic);
      reading.current.get(topic)?.();
      reading.current.delete(topic);
    } else {
      next.add(topic);
      // (an open row asks the link for its topic: what comes is overheard above)
      if (!reading.current.has(topic)) reading.current.set(topic, link.subscribe(topic, () => undefined));
    }
    setOpen(next);
  };

  const words = filter.trim().toLowerCase();
  const shown = words ? topics.filter((c) => c.topic.toLowerCase().includes(words) || c.schemaName.toLowerCase().includes(words)) : topics;
  return (
    <Pane id="topics" title="Topics" open={false}>
      <input className="pg-input" type="search" placeholder="Filter topics" spellCheck={false} aria-label="Filter topics"
        value={filter} onChange={(event) => setFilter(event.target.value)} />
      <div className="pg-topics" role="list">
        {link && shown.map((c) => (
          <Row key={c.topic} link={link} topic={c.topic} schema={c.schemaName} heard={heard.current.get(c.topic)}
            open={open.has(c.topic)} onToggle={() => toggle(c.topic)} />
        ))}
      </div>
    </Pane>
  );
}
