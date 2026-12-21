// Hear: how loud the room is to the robot (ears/level), what its voice is doing (voice/state) and the words it heard
// (voice/heard). The words are kept from the start, folded or not; the level is read only while the pane is open.
// And the person talks to their lamp here (mirror #53): their words are said by the room's person, as `python -m pai.sim_worker hear`
// has them said (the sim's sim/sense service), so the lamp hears them as it hears anyone: voice/heard, partly then whole.
// Typed, or spoken where this browser turns speech into words (its own speech recognition).
// And the room's people walk in and leave at a press (#76: a developer tries their lamp by hand between runs, as
// `python -m pai.sim_worker people 1` and `0` have it, the sim's sim/sense service): how many are there, from sim/stage's people (not
// room/presence, which is whether the lamp's own camera sees a face).

import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Button } from './controls';
import { Icon } from './controls';
import { Pane, usePaneOpen, useRoomLive } from './Pane';
import { useSpeech, useTopic } from './simtopics';
import { Lines } from './Say';
import { reachy } from '../reachy';

const recipient = reachy ? 'Reachy Mini' : 'your lamp';

function Heard({ physical }: { physical: boolean }) {
  const live = useRoomLive(), open = usePaneOpen();
  const [level, setLevel] = useState(0);
  const [voice, setVoice] = useState('');
  useTopic(live?.link, 'ears/level', (message) => {
    const db = (message as { level_db?: unknown })?.level_db;
    if (typeof db === 'number') setLevel(Math.min(1, Math.max(0, 10 ** (db / 20) * 4)));
  }, open);
  useTopic(live?.link, 'voice/state', (message) => setVoice(String((message as { state?: unknown })?.state ?? '')), open);
  const heard = useSpeech(live?.link, 'voice/heard');
  return (
    <>
      <div className="pg-hear-row">
        <span className="pg-meter" role="meter" aria-label="Sound level" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(level * 100)}>
          <i style={{ width: `${level * 100}%` }} />
        </span>
        {voice && <span className="pg-chip" data-state={voice}>{voice}</span>}
      </div>
      <Lines lines={heard} empty="Nothing heard yet." />
      {!physical && <Talk />}
      {!physical && <People />}
    </>
  );
}

// (Chrome's and Safari's speech recognition, where there is one: none in Firefox, where the box alone is offered)
type Recognition = { lang: string; interimResults: boolean; continuous: boolean; start(): void; stop(): void; abort(): void;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onend: (() => void) | null; onerror: ((event: { error: string }) => void) | null };
const Listener = typeof window === 'undefined' ? undefined
  : ((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition) as (new () => Recognition) | undefined;

function Talk() {
  const live = useRoomLive();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [problem, setProblem] = useState('');
  const ear = useRef<Recognition | null>(null);
  useEffect(() => () => ear.current?.abort(), []);
  const say = async (words: string) => {
    const line = words.trim();
    if (!line || !live) return;
    setBusy(true);
    setProblem('');
    try {
      await live.link.call('sim/sense', { sense: 'hear', value: line });
      setText('');
    } catch (error) {
      setProblem(error instanceof Error ? error.message : reachy ? 'Reachy Mini did not hear it.' : 'Your lamp did not hear it.');
    } finally {
      setBusy(false);
    }
  };
  const send = (event: FormEvent) => { event.preventDefault(); void say(text); };
  const listen = () => {
    if (!Listener) return;
    if (listening) { ear.current?.stop(); return; }
    const one = new Listener();
    one.lang = navigator.language || 'en-US';
    one.interimResults = true;
    one.continuous = false;
    one.onresult = (event) => {
      const words = Array.from(event.results).map((result) => result[0]?.transcript ?? '').join(' ');
      setText(words);
      if (event.results[event.results.length - 1]?.isFinal) void say(words);   // (said as soon as the person stops)
    };
    one.onerror = (event) => setProblem(event.error === 'not-allowed' ? 'This page may not use your microphone: allow it in the browser.'
      : event.error === 'no-speech' ? 'No words heard: try again.' : 'Your words could not be heard.');
    one.onend = () => setListening(false);
    ear.current = one;
    setProblem('');
    setListening(true);
    one.start();
  };
  return (
    <>
      <form className="pg-say" onSubmit={send}>
        <input value={text} onChange={(event) => setText(event.target.value)} placeholder={`Talk to ${recipient}`} maxLength={300}
               aria-label={`Words for ${recipient} to hear`} disabled={!live} />
        {Listener && <button type="button" className={`icon-button pg-mic${listening ? ' is-on' : ''}`} aria-pressed={listening}
          aria-label={listening ? 'Stop listening' : `Speak to ${recipient}`} title={listening ? 'Stop listening' : `Speak to ${recipient}`}
          disabled={!live} onClick={listen}><Icon name="mic" size={17} /></button>}
        <Button kind="plain" small icon="send" busy={busy} disabled={!live || !text.trim()} type="submit" aria-label={`Send to ${recipient}`} />
      </form>
      {problem && <p className="pg-pane-problem" role="alert">{problem}</p>}
    </>
  );
}

function People() {
  const live = useRoomLive();
  const [here, setHere] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);       // (a test or a try playing: its people are its own, not changed here)
  const [busy, setBusy] = useState<'' | 'in' | 'out'>('');
  const [problem, setProblem] = useState('');
  useTopic(live?.link, 'sim/stage', (message) => {
    const stage = (live?.cast?.(message) ?? message) as { people?: unknown; playing?: unknown };
    if (Array.isArray(stage?.people)) setHere(stage.people.length);
    setPlaying(stage?.playing === true);
  });
  const move = async (come: boolean) => {
    if (!live) return;
    setBusy(come ? 'in' : 'out');
    setProblem('');
    try {
      await live.link.call('sim/sense', { sense: 'people', value: come ? '1' : '0' });
    } catch (error) {
      setProblem(error instanceof Error ? error.message : 'The simulator did not answer.');
    } finally {
      setBusy('');
    }
  };
  return (
    <>
      <div className="pg-people" role="group" aria-label="People">
        <span className="pg-people-now">{playing ? 'Playing now' : here === null ? 'People here' : here === 0 ? 'Nobody here' : here === 1 ? 'One person here' : `${here} people here`}</span>
        <Button kind="plain" busy={busy === 'in'} disabled={!live || playing || (here ?? 0) > 0 || busy !== ''} onClick={() => void move(true)}>Walk in</Button>
        <Button kind="plain" busy={busy === 'out'} disabled={!live || playing || here === 0 || busy !== ''} onClick={() => void move(false)}>Leave</Button>
      </div>
      {problem && <p className="pg-pane-problem" role="alert">{problem}</p>}
    </>
  );
}

export function Hear({ physical = false }: { physical?: boolean } = {}) {
  return <Pane id="hear" title="Hear"><Heard physical={physical} /></Pane>;
}
