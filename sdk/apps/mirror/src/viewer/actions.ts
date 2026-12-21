import type { Link } from '../link';

type Value = Record<string, unknown>;
/** A row: its icon, its bubble and its line, given the message, whom it names ("Mia and Leo") and whose it is ("Your",
    "Jo's"); `over`, a person it concerns that the message names another way (a side of the bed). */
type Row = { icon: string | ((v: Value) => string); short: (v: Value, whose: string) => string; line: (v: Value, them: string, whose: string) => string;
  over?: (v: Value, room: string) => string | undefined };

const str = (value: unknown) => (typeof value === 'string' || typeof value === 'number' ? String(value).trim() : '');
const first = (value: unknown) => str(Array.isArray(value) ? value[0] : value);
const to = (them: string) => (them ? ` to ${them}` : '');
const named = (where: unknown, plain = '') => { const one = first(where) || plain; return one ? one[0].toUpperCase() + one.slice(1) : ''; };
const clip = (text: string, most: number) => (text.length > most ? `${text.slice(0, most - 1).trimEnd()}…` : text);
const shut = (v: Value) => /^(clos|shut)/.test(first(v.state));
const quiet = (v: Value) => /whisper|quiet|low/.test(first(v.level));
const yours = (whose: string) => (whose === 'Your' ? 'your' : whose);

/** Who sleeps on which side of a room's bed, as bed/buzz names a side (the bedside room's facts: left You, right Jo). */
const BED_SIDES: Record<string, Record<string, string>> = { 'bedside-table': { left: 'you', right: 'jo' } };

/** The topics a lamp's program publishes to act, and how each shows. */
export const ACTIONS: Record<string, Row> = {
  'messages/send': {
    icon: '📱', short: (v) => (v.photo ? 'Photo from Lamp' : 'Message from Lamp'),
    line: (v, them) => `Lamp sent ${v.photo ? 'the photo' : str(v.text) ? `“${str(v.text)}”` : 'a message'}${to(them)}`,
  },
  'photo/take': { icon: '📸', short: () => 'Click!', line: () => 'Lamp took the photo' },
  // (the meeting room's and the office reception's, from Rooms' acts.ts, #278: one table)
  'phone/call': { icon: '📞', short: (v) => `Calling ${first(v.to)}`.trim(), line: (v, them) => `Lamp is calling ${them || first(v.to) || 'someone'} on the phone` },
  'lobby/badge': {
    icon: '🪪', short: (v) => (first(v.kind) === 'staff' ? 'Staff day badge' : 'Visitor badge'),
    line: (v, them) => `Lamp printed a ${first(v.kind) === 'staff' ? 'staff day' : 'visitor'} badge${them ? ` for ${them}` : ''}`,
  },
  'work/calendar/book': {
    icon: '📅', short: (v) => `Booked: ${first(v.day)} ${first(v.start)}`.trim(),
    line: (v) => `Lamp booked ${first(v.title) || 'a meeting'}${first(v.day) || first(v.start) ? `: ${`${first(v.day)} ${first(v.start)}`.trim()}` : ''}${first(v.guest) ? `, with ${first(v.guest)}` : ''}`,
  },
  'hotel/call': { icon: '📞', short: (v) => `Calling ${first(v.room)}`.trim(), line: (v) => (first(v.room) ? `Lamp is calling room ${first(v.room)}` : 'Lamp is making a call') },
  'hotel/wake_up': {
    icon: '⏰', short: (v) => `Wake-up ${first(v.at ?? v.time)}`.trim(),
    line: (v) => `Lamp booked a wake-up call${first(v.room) ? ` for room ${first(v.room)}` : ''}${first(v.at ?? v.time) ? ` at ${first(v.at ?? v.time)}` : ''}`,
  },
  'hotel/key_card': { icon: '🔑', short: () => 'New key card', line: (v) => `Lamp made a new key card${first(v.room) ? ` for room ${first(v.room)}` : ''}` },
  'hotel/taxi': {
    icon: '🚕', short: () => 'Taxi booked',
    line: (v) => `Lamp booked a taxi${first(v.at ?? v.time) ? ` for ${first(v.at ?? v.time)}` : ''}${first(v.where ?? v.destination) ? ` to ${first(v.where ?? v.destination)}` : ''}`,
  },
  'music/play': {
    icon: '🎵', short: (v) => (first(v.title) ? `${v.cue ? 'Up next: ' : '♪ '}${first(v.title)}` : first(v.mood) ? `${named(v.mood)} music` : 'Music on'),
    line: (v) => v.cue && first(v.title) ? `Lamp picked ${first(v.title)} for track ${first(v.cue)}` : `Lamp put on ${first(v.title) || (first(v.mood) ? `${first(v.mood)} music` : 'music')}`,
  },
  'club/mic': { icon: '🎤', short: (v) => (v.open ? 'Mic on' : 'Mic off'), line: (v) => `Lamp turned the mic ${v.open ? 'on' : 'off'}` },
  'music/volume': {
    icon: '🔊', short: (v) => `Music ${first(v.level ?? v.volume)}`.trim(),
    line: (v) => { const level = first(v.level ?? v.volume); return level === 'low' ? 'Lamp turned the music down' : level === 'high' ? 'Lamp turned the music up' : `Lamp set the music to ${level || 'a new volume'}`; },
  },
  // (the bedside room's words, from its author, Mirror customize, 18 Dec; other rooms' places by their own names)
  'home/lights': {
    icon: '💡',
    short: (v) => { const n = Number(first(v.level)), where = named(v.where); return (n === 0 ? `${where} light off` : `${where} light: ${n >= 3 ? 'bright' : 'dim'}`).trim(); },
    line: (v) => { const n = Number(first(v.level)), it = first(v.where) ? `the ${first(v.where)} light` : 'the light'; return n === 0 ? `Lamp turned ${it} off` : n >= 3 ? `Lamp turned ${it} up bright` : `Lamp dimmed ${it}`; },
  },
  'home/speaker': {
    icon: '🔊', short: (v) => `${named(v.where)} speaker${str(v.text) ? `: “${clip(str(v.text), 28)}”` : ''}`.trim(),
    line: (v) => `Lamp spoke through the ${first(v.where) ? `${first(v.where)} ` : ''}speaker${str(v.text) ? `: “${clip(str(v.text), 90)}”` : ''}`,
  },
  'alarm/set': {
    icon: '⏰', short: (v, whose) => `${whose || 'An'} alarm: ${first(v.time ?? v.at)}`,
    line: (v, _them, whose) => `Lamp set ${whose ? yours(whose) : 'an'} alarm for ${first(v.time ?? v.at)}`,
  },
  'home/gate': {
    icon: '🚧', short: (v) => `${named(first(v.where) === 'stairs' ? 'stair' : v.where)} gate ${shut(v) ? 'shut' : 'open'}`.trim(),
    line: (v) => `Lamp ${shut(v) ? 'shut' : 'opened'} the ${first(v.where) === 'stairs' ? 'stair ' : first(v.where) ? `${first(v.where)} ` : ''}gate`,
  },
  'home/door': {
    icon: (v) => (/^lock/.test(first(v.state)) ? '🔒' : /^unlock/.test(first(v.state)) ? '🔓' : '🚪'),
    short: (v) => `${named(v.where)} door ${first(v.state)}`.trim(),
    line: (v) => { const it = first(v.state); return `Lamp ${/^lock/.test(it) ? 'locked' : /^unlock/.test(it) ? 'unlocked' : /^open/.test(it) ? 'opened' : 'closed'} the ${first(v.where) ? `${first(v.where)} ` : ''}door`; },
  },
  'home/scene': { icon: '🎬', short: (v) => `${named(v.scene, 'New')} mode`, line: (v) => `Lamp set the room to ${first(v.scene) || 'a new scene'}` },
  'media/control': {
    icon: (v) => ({ pause: '⏸️', stop: '⏹️' }[first(v.action)] ?? '▶️'),
    short: (v) => { const act = first(v.action); return act === 'pause' ? 'Film paused' : act === 'stop' ? 'Film stopped' : first(v.title) ? `Playing ${first(v.title)}` : 'Film playing'; },
    line: (v) => { const act = first(v.action); return act === 'pause' ? 'Lamp paused the film' : act === 'stop' ? 'Lamp stopped the film' : `Lamp ${first(v.title) ? `put on ${first(v.title)}` : 'played the film'}`; },
  },
  'bed/buzz': {
    icon: '📳', over: (v, room) => BED_SIDES[room]?.[first(v.side)],
    short: (v, whose) => (whose ? `${whose} pillow buzzes` : `${named(v.side, 'The')} pillow buzzes`),
    line: (v, _them, whose) => `Lamp buzzed ${whose ? yours(whose) : first(v.side) ? `the ${first(v.side)}` : 'a'} pillow`,
  },
  'voice/volume': { icon: (v) => (quiet(v) ? '🤫' : '🔊'), short: (v) => (quiet(v) ? 'Whispering' : 'Full voice'), line: (v) => (quiet(v) ? 'Lamp whispers from now on' : 'Lamp speaks in its full voice again') },
};

/** Topics that show themselves already (words heard, the light, the body) or are the room's own, never an action. */
const SHOWN = /^(voice\/(said|heard)|light\/|body\/|camera\/|sim\/|ears\/|speech\/|motion\/|joint|sound\/|world\/|room\/|humans\/|eyes\/|air\/)/;   // (and what the sim itself sends: world/state twice a second)

export type Action = { topic: string; icon: string; short: string; line: string; who: string[] };
export type Person = { id: string; name?: string };

/** Fields that may name the people an action concerns. */
const NAMED = ['to', 'who', 'guest', 'name', 'for', 'person', 'people'];

/** How the room shows `message` published on `topic` in `room`: its icon and words, and whom it concerns (ids of
    `people` it names; none: the lamp's own doing, shown over the lamp). */
export function actionOf(topic: string, message: unknown, people: Person[] = [], room = ''): Action {
  const v: Value = message && typeof message === 'object' && !Array.isArray(message) ? message as Value : {};
  const row = ACTIONS[topic];
  const said = [...NAMED.flatMap((key) => (Array.isArray(v[key]) ? v[key] as unknown[] : [v[key]])).map(str), row?.over?.(v, room) ?? ''].filter(Boolean);
  const find = (one: string) => people.find((person) => [person.id, person.name].some((n) => n && n.toLowerCase() === one.toLowerCase()));
  const who = [...new Set(said.map(find).filter((one): one is Person => !!one).map((one) => one.id))];
  const names = [...new Set(said.map((one) => find(one)?.name ?? (one.toLowerCase() === 'you' ? 'You' : one)))];
  const them = names.map((name) => (name === 'You' ? 'you' : name)).join(' and ');
  const whose = names.length === 1 ? (names[0] === 'You' ? 'Your' : `${names[0]}'s`) : '';
  if (!row) return { topic, icon: '📡', short: `Lamp sent: ${topic}`, line: `Lamp sent: ${topic}`, who };
  const icon = typeof row.icon === 'function' ? row.icon(v) : row.icon;
  return { topic, icon, short: row.short(v, whose), line: row.line(v, them, whose), who };
}

type Step = { do?: string; topic?: string; then?: Step[]; else?: Step[] };
type Moment = { name?: string; steps?: Step[]; goals?: { topic?: string }[]; topics?: string[] };

/** The topics a moment's checks and `if` steps read that its own steps never publish: what its lamp is to do. */
export function actionTopics(moment: Moment | undefined): string[] {
  if (!moment) return [];
  const every = (steps: Step[] = []): Step[] => steps.flatMap((one) => [one, ...every(one?.then), ...every(one?.else)]);
  const steps = every(moment.steps);
  const room = new Set(steps.filter((one) => one?.do === 'event' || one?.do === 'publish').map((one) => one.topic));
  const read = [...(moment.goals ?? []).map((one) => one?.topic), ...steps.filter((one) => one?.do === 'if').map((one) => one.topic)];
  return [...new Set(read.filter((topic): topic is string => typeof topic === 'string' && !!topic && !room.has(topic) && !SHOWN.test(topic)))];
}

/** How long after subscribing a message is taken for the topic's last one, kept (latest=True), not one sent now. */
const KEPT_MS = 400;

/** Calls `shown` with each action the lamp's program takes, as it takes it: the table's topics always, and the topics
    the moment playing checks (a room's own, unknown to the table, shown as "Lamp sent: <topic>"). Returns the stop. */
export function watchActions(link: Link, shown: (action: Action) => void): () => void {
  let scene: { moments?: Moment[]; name?: string; in?: string; like?: string } | null = null, moment = '', people: Person[] = [];
  const subscribed = new Map<string, () => void>();
  const listen = (topic: string) => {
    if (subscribed.has(topic)) return;
    const since = performance.now();
    subscribed.set(topic, link.subscribe(topic, (message) => {
      if (performance.now() - since < KEPT_MS) return;
      // (emptied before a test, so nothing of the last run's is read in it: roomtests.forget. No action of the lamp's)
      if (message && typeof message === 'object' && !Object.keys(message).length) return;
      // (the room's own steps publish some topics: one published by them is not the lamp's)
      if (!ACTIONS[topic] && !actionTopics(scene?.moments?.find((one) => one?.name === moment)).includes(topic)) return;
      shown(actionOf(topic, message, people, scene?.in ?? scene?.like ?? scene?.name ?? ''));   // (a test plays "in" its room)
    }));
  };
  const sync = () => {
    const now = scene?.moments?.find((one) => one?.name === moment);
    for (const topic of [...Object.keys(ACTIONS), ...actionTopics(now)]) listen(topic);
  };
  const stops = [
    link.subscribe('sim/scene', (message) => { scene = message as typeof scene; sync(); }),
    link.subscribe('sim/stage', (message) => {
      const now = message as { moment?: string; people?: Person[] } | null;
      people = Array.isArray(now?.people) ? now!.people.filter((one) => one && typeof one.id === 'string') : [];
      if ((now?.moment ?? '') !== moment) { moment = now?.moment ?? ''; sync(); }
    }),
  ];
  sync();
  return () => { stops.forEach((stop) => stop()); subscribed.forEach((stop) => stop()); subscribed.clear(); };
}
