// Publish and Call: send a message on any topic, or call any service of the sim with a JSON request and read its reply,
// as Mirror's Publish and Call pane does.

import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Button } from './controls';
import { Pane, useRoomLive } from './Pane';
import './panes.css';
import { shortened } from './readings';
import { clock, useLinkLists } from './useLink';

/** A request to begin from, for the services Mirror's DESIGN.md names; others begin from {}. */
const EXAMPLES: Record<string, unknown> = {
  'voice/say': { text: 'Hello from the mirror' },
  'body/mood': { gesture: 'nod' },
  'body/gaze': {},
  'actions/call': { op: 'call', name: '', args: {} },
  'skills/call': { op: 'call', name: '', args: {} },
  'think/fast': { prompt: 'A warm one-line hello' },
  'think/slow': { task: "Check tomorrow's weather" },
};
const example = (name: string) =>
  JSON.stringify(EXAMPLES[name] ?? (/echo/.test(name) ? { hello: 'mirror' } : {}), null, 1).replace(/\n\s*/g, ' ');
type Note = { text: string; bad: boolean };
const errorText = (error: unknown) => (error instanceof Error ? error.message : String(error));

export function PublishCall() {
  const link = useRoomLive()?.link;
  const { topics, services } = useLinkLists(link);

  const [topic, setTopic] = useState('');
  const [message, setMessage] = useState('{"x": 1}');
  const [sent, setSent] = useState<Note | null>(null);
  const published = useRef('');
  // (the sim acknowledges nothing it takes; only a refusal comes back, and it is shown beside Publish)
  useEffect(() => {
    if (!link) return;
    const before = link.onRefused;
    link.onRefused = (refused, why) => {
      before(refused, why);
      if (refused === published.current) setSent({ text: `refused by the sim: ${why}`, bad: true });
    };
    return () => { link.onRefused = before; };
  }, [link]);
  const publish = (event: FormEvent) => {
    event.preventDefault();
    const on = topic.trim();
    if (!link) return;
    if (!on) { setSent({ text: 'a topic first', bad: true }); return; }
    let body: unknown;
    try { body = JSON.parse(message); } catch (error) { setSent({ text: `not JSON: ${errorText(error)}`, bad: true }); return; }
    try {
      link.publish(on, body);
      published.current = on;
      setSent({ text: `sent on ${on} at ${clock()}`, bad: false });
    } catch (error) { setSent({ text: errorText(error), bad: true }); }
  };

  // The service the person calls: the first offered until they choose another. It stays chosen through a lost link and
  // through a sim that comes back without it: then it is listed as not offered and Call refuses, rather than another
  // service taking a request written for this one.
  const [chosen, setChosen] = useState('');
  const [request, setRequest] = useState('{}');
  const edited = useRef(false);
  const [called, setCalled] = useState<Note | null>(null);
  const [reply, setReply] = useState<{ text: string; bad: boolean } | null>(null);
  const [calling, setCalling] = useState(false);
  useEffect(() => {
    if (!chosen && services.length) {
      setChosen(services[0]);
      if (!edited.current) setRequest(example(services[0]));
    }
  }, [services, chosen]);
  const missing = chosen !== '' && !services.includes(chosen);
  const call = (event: FormEvent) => {
    event.preventDefault();
    if (!link) return;
    if (!chosen || missing) {
      setCalled({ text: chosen ? `${chosen} is not offered now: nothing was called` : 'the robot offers no services yet', bad: true });
      return;
    }
    let body: unknown;
    try { body = JSON.parse(request || '{}'); } catch (error) { setCalled({ text: `not JSON: ${errorText(error)}`, bad: true }); return; }
    const started = performance.now();
    const name = chosen;
    setCalling(true);
    setCalled({ text: `calling ${name}…`, bad: false });
    link.call(name, body).then((answer) => {
      setCalled({ text: `${name} replied in ${Math.round(performance.now() - started)} ms`, bad: false });
      setReply({ text: typeof answer === 'string' ? answer : JSON.stringify(shortened(answer), null, 2), bad: false });
    }, (error: unknown) => {
      setCalled({ text: `${name} failed after ${Math.round(performance.now() - started)} ms`, bad: true });
      setReply({ text: errorText(error), bad: true });
    }).finally(() => setCalling(false));
  };

  return (
    <Pane id="publish" title="Publish and Call" open={false}>
      <form className="pg-form" onSubmit={publish} aria-label="Publish">
        <input className="pg-input" list="pg-topic-names" placeholder="topic, e.g. my/topic" spellCheck={false}
          aria-label="Topic to publish on" value={topic} onChange={(event) => setTopic(event.target.value)} />
        <datalist id="pg-topic-names">{topics.map((c) => <option key={c.topic} value={c.topic} />)}</datalist>
        <textarea className="pg-input pg-code" rows={4} spellCheck={false} aria-label="Message (JSON)"
          value={message} onChange={(event) => setMessage(event.target.value)} />
        <div className="pg-form-row">
          <Button type="submit" disabled={!link}>Publish</Button>
          {sent && <span className={`pg-note${sent.bad ? ' bad' : ''}`} role="status">{sent.text}</span>}
        </div>
      </form>
      <h2>Call</h2>
      <form className="pg-form" onSubmit={call} aria-label="Call">
        <select className="pg-input" aria-label="Service" value={missing ? '' : chosen}
          onChange={(event) => {
            if (!event.target.value) return;
            setChosen(event.target.value);
            if (!edited.current) setRequest(example(event.target.value));
          }}>
          {missing && <option value="">{chosen} (not offered)</option>}
          {services.map((name) => <option key={name} value={name}>{name}</option>)}
        </select>
        <textarea className="pg-input pg-code" rows={4} spellCheck={false} aria-label="Request (JSON)" value={request}
          onChange={(event) => { edited.current = true; setRequest(event.target.value); }} />
        <div className="pg-form-row">
          <Button type="submit" busy={calling} disabled={!link}>Call</Button>
          {called && <span className={`pg-note${called.bad ? ' bad' : ''}`} role="status">{called.text}</span>}
        </div>
        {reply && <pre className={`pg-json${reply.bad ? ' bad' : ''}`} aria-live="polite">{reply.text}</pre>}
      </form>
    </Pane>
  );
}
