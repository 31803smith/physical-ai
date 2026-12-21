// Say: the lines the robot said (voice/said), and a line for it to say now (the voice/say service, as `pai say` does).
// They are spoken out loud by Sound in the room's top bar (devices/Sound.tsx), off until pressed, as in Mirror.

import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Button } from './controls';
import { Pane, useRoomLive } from './Pane';
import { useSpeech, type Line } from './simtopics';

/** Lines heard or said, newest last, kept scrolled to the newest unless the person scrolled up to read. */
export function Lines({ lines, empty }: { lines: Line[]; empty: string }) {
  const list = useRef<HTMLOListElement>(null);
  const stuck = useRef(true);
  useEffect(() => { const box = list.current; if (box && stuck.current) box.scrollTop = box.scrollHeight; }, [lines]);
  if (!lines.length) return <p className="muted pg-lines-empty">{empty}</p>;
  return (
    <ol className="pg-lines" ref={list} aria-live="polite"
        onScroll={(event) => { const box = event.currentTarget; stuck.current = box.scrollHeight - box.scrollTop - box.clientHeight < 24; }}>
      {lines.map((line) => <li key={line.id} className={line.finished ? '' : 'is-partial'}>{line.text}</li>)}
    </ol>
  );
}

function Speech() {
  const live = useRoomLive();
  const said = useSpeech(live?.link, 'voice/said');
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');
  const send = async (event: FormEvent) => {
    event.preventDefault();
    const line = text.trim();
    if (!line || !live) return;
    setBusy(true);
    setProblem('');
    try {
      await live.link.call('voice/say', { text: line });
      setText('');
    } catch (error) {
      setProblem(error instanceof Error ? error.message : 'Your robot did not say it.');
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <Lines lines={said} empty="Nothing said yet." />
      <form className="pg-say" onSubmit={send}>
        <input value={text} onChange={(event) => setText(event.target.value)} placeholder="Something to say" maxLength={300}
               aria-label="A line for your robot to say" disabled={!live} />
        <Button kind="plain" small icon="send" busy={busy} disabled={!live || !text.trim()} type="submit">Say</Button>
      </form>
      {problem && <p className="pg-pane-problem" role="alert">{problem}</p>}
    </>
  );
}

export function Say() {
  return <Pane id="say" title="Say"><Speech /></Pane>;
}
