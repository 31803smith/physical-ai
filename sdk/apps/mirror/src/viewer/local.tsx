import { liveComedy } from './comedy';
import { RobotCredit } from './RobotCredit';
import { reachy } from './reachy';
import { authorKit } from './roomKit';
import { LocalReplay } from './LocalReplay';
import { connectClub } from './club';
import { SoundButton } from './devices/Sound';
import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { LIVE_ROOM, Room, type RoomReady } from './Room';
import * as THREE from 'three';
import { registerEnvironment, roomOf, type Room as Environment } from './rooms';
import { RoomLive } from './panes/Pane';
import { See } from './panes/See';
import { Hear } from './panes/Hear';
import { Say } from './panes/Say';
import { Body } from './panes/Body';
import { Touch } from './panes/Touch';
import { Feel } from './panes/Feel';
import { Topics } from './panes/Topics';
import { PublishCall } from './panes/PublishCall';
import { ActionBubbles } from './ActionBubbles';
import { RecordButton } from './RecordButton';
import { useClips } from './useclips';
import './viewer.css';
import './panes/panes.css';

let localLamp: RoomReady['lamp'] | null = null;

function waitForGuests(lamp: RoomReady['lamp'] | null) {
  localLamp = lamp;
  if (lamp) lamp.office.waitForGuests = true;
}

function Viewer({ environment, address }: {
  environment: Pick<Environment, 'id' | 'label' | 'club' | 'comedy'>;
  address?: string;
}) {
  const [ready, setReady] = useState<RoomReady | null>(null);
  useEffect(() => {
    if (environment.comedy && ready && !new URLSearchParams(location.search).has('checkRoom'))
      return liveComedy(ready.link);
    return undefined;
  }, [environment.comedy, ready]);
  const [desktop] = useState(() => matchMedia('(min-width: 900px)'));
  const [wide, setWide] = useState(desktop.matches);
  const [open, setOpen] = useState(wide);
  const insets = { left: open && wide ? 320 : 0, top: 64 };
  const clips = useClips(ready && { ...ready, name: reachy ? 'Reachy Mini' : 'Lamp', room: environment.label });
  useEffect(() => {
    const resize = () => {
      setWide(desktop.matches);
      // A docked panel becomes an overlay at phone widths. Leave the room visible.
      if (!desktop.matches) setOpen(false);
    };
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !document.querySelector('dialog[open]')) setOpen(false);
    };
    desktop.addEventListener('change', resize);
    window.addEventListener('keydown', close);
    return () => {
      desktop.removeEventListener('change', resize);
      window.removeEventListener('keydown', close);
    };
  }, [desktop]);
  return <>
    <div onPointerDown={() => { if (!wide) setOpen(false); }}>
      <Room practice={!address} room={environment.id} connectRoom={environment.club ? connectClub : undefined} link={address ?? "/"} insets={insets} onLamp={address ? undefined : waitForGuests} onReady={setReady} />
      <ActionBubbles ready={ready} caption={false} insets={insets} />
    </div>
    <RoomLive.Provider value={ready}>
      <header className="viewer-bar">
      <button className="toggle" aria-controls="panes" aria-expanded={open} onClick={() => setOpen(!open)}>Panes</button>
      <h1>{environment.label}{reachy && ' · Reachy Mini'}</h1>
      {reachy && <RobotCredit />}
      {!address && <SoundButton prompt={environment.club || environment.comedy} lampOnly={environment.comedy} />}
      <RecordButton clips={clips} />
      </header>
      <aside id="panes" className="viewer-panes pg-panes" hidden={!open}>
        <See lampOnly={!address} /><Hear physical={!!address} /><Say /><Body /><Touch /><Feel /><Topics /><PublishCall />
      </aside>
    </RoomLive.Provider>
  </>;
}

function watchRoom(local: HTMLMetaElement) {
  const warning = document.createElement('div');
  warning.setAttribute('role', 'alert');
  warning.style.cssText = 'position:fixed;bottom:16px;left:16px;right:16px;z-index:1000;background:#392021;color:white;padding:16px;border-radius:10px';
  async function check() {
    try {
      const response = await fetch('/preview.json', { cache: 'no-store' });
      const state = await response.json();
      if (state.name !== local.content) return;
      if (state.error) {
        warning.textContent = state.error + ' Save to retry.';
        document.body.appendChild(warning);
      } else {
        warning.remove();
        if (state.world !== undefined && state.world !== local.dataset.world) {
          location.reload();
          return;
        }
        if (state.room !== local.dataset.revision) {
          if (!localLamp || document.querySelector('.viewer-error, .pg-room-state.is-failed')) {
            location.reload();
            return;
          }
          local.dataset.revision = state.room;
          localLamp.office.select(local.content, true);
        }
      }
    } catch {
      // A temporary disconnect should not discard the last working view.
    }
    window.setTimeout(check, 250);
  }
  void check();
}

export function mount(id: string) {
  // Only the SDK loopback server supplies a live target. Never read one from the URL.
  const live = document.querySelector<HTMLMetaElement>('meta[name="pai-live"]');
  if (id === 'live' && location.hostname === '127.0.0.1' && live?.content) {
    const label = 'Live · ' + live.dataset.name;
    document.title = label;
    createRoot(document.body.appendChild(document.createElement('main'))).render(
      <Viewer environment={{ id: LIVE_ROOM, label }} address={live.content} />
    );
    return;
  }
  const replay = new URLSearchParams(location.search).get("replay");
  const local = document.querySelector<HTMLMetaElement>('meta[name="pai-local-room"]');
  if (local?.content === id) {
    const compiled = local.dataset.compiled === 'true';
    const bundled = compiled ? roomOf(id)?.load : undefined;
    if (!compiled && !replay && !new URLSearchParams(location.search).has('checkRoom')) watchRoom(local);
    const loose: Set<string> | undefined = local.dataset.loose ? new Set(JSON.parse(local.dataset.loose)) : undefined;
    const fail = (error: unknown) => {
      document.querySelector('.viewer-error')?.remove();
      const alert = document.createElement('p');
      alert.style.cssText = 'position:fixed;inset:auto 1rem 1rem;z-index:1100;background:#392021;color:white;padding:1rem;border-radius:10px';
      alert.className = 'viewer-error';
      alert.setAttribute('role', 'alert');
      alert.textContent = `Check room/${id}.ts and save to retry. ${error}`;
      document.body.appendChild(alert);
    };
    registerEnvironment({
      comedy: local.dataset.comedy === 'true',
      id, loose, onError: fail, club: local.dataset.music === 'club', label: local.dataset.title || id, folder: true, order: 0,
      picture: '/mirror/rooms/' + id + '.jpg',
      load: async () => ({
        async build(ctx) {
          const path = '/local-room-' + local.content + '.js?v=' + encodeURIComponent(local.dataset.revision!);
          if (compiled && !bundled) throw new Error('Rebuild Mirror with the environment folder');
          const room = bundled ? await bundled() : await import(/* @vite-ignore */ path);
          if (typeof room.build !== 'function') throw new Error('Expected export function build(ctx)');
          const canvas = ctx.renderer.domElement;
          delete canvas.dataset.roomGeometry;
          const tools = local.dataset.palette ? authorKit(ctx, JSON.parse(local.dataset.palette)) : undefined;
          const view = await room.build({ ...ctx, THREE, kit: tools?.kit });
          if (!view?.root?.isObject3D || typeof view.dispose !== 'function') {
            throw new Error('Return a Three.js root and a dispose function');
          }
          if (tools) {
            const manual = local.dataset.music === 'club' || local.dataset.comedy === 'true';
            const existing = canvas.getAttribute('data-room-geometry');
            const geometry = tools.report(view.root, manual);
            // Only export kit marks in environments with hand-built bodies.
            if (manual) {
              const base = existing ? JSON.parse(existing) : geometry;
              canvas.dataset.roomGeometry = JSON.stringify({
                ...base, kitSolids: geometry.solids, changes: geometry.changes,
              });
            } else canvas.dataset.roomGeometry = JSON.stringify(geometry);
            document.querySelector('.kit-changes')?.remove();
            if (geometry.changes.length) {
              const note = document.createElement('div');
              note.className = 'kit-changes';
              note.setAttribute('role', 'status');
              note.style.cssText = 'position:fixed;bottom:1rem;right:1rem;max-width:28rem;max-height:25vh;overflow:auto;z-index:100;background:#242217;color:white;padding:1rem;border-radius:10px';
              note.textContent = geometry.changes.join(' ');
              document.body.appendChild(note);
            }
          }
          if (view.update) {
            const update = view.update.bind(view);
            view.update = (time: number, dt: number) => {
              try { update(time, dt); }
              catch (error) { view.update = undefined; fail(error); }
            };
          }
          return view;
        },
      }),
    });
  }
  const environment = roomOf(id);
  document.title = environment ? environment.label + ' · Mirror' : 'Mirror';
  const root = document.body.appendChild(document.createElement('main'));
  createRoot(root).render(environment ? replay ? <LocalReplay room={id} label={environment.label} token={replay} /> : <Viewer environment={environment} /> :
    <p className="viewer-error" role="alert">Open the room again with pai env open from the same terminal. For a moved or copied source, inspect it first and use pai env open &lt;source-folder&gt; --trust only if you trust its code.</p>);
}
