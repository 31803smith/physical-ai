// Per-build helpers use the palette attached by the SDK to this local preview.
// Positions are bottom centres. Build in metres, fit, then turn and place.
import * as T from 'three';
import type { RoomBuild, RoomContext } from '../rooms/index';
import { surface, box, part, sign, panel, pendant, release, merge } from '../rooms/kit';
import { boards, plaster, counter, shelves, plant } from '../rooms/counter-kit';

import * as common from '../rooms/kit';
import * as office from '../rooms/office-kit';
import * as shop from '../rooms/counter-kit';
import { characterModel } from './person';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';



type XYZ = [number, number, number];
type Item = { position: XYZ; size: XYZ; turn: number; color: string } & (
  | { part: 'counter'; top: string }
  | { part: 'shelf'; rows: number }
  | { part: 'sign'; text: string; ink: string }
  | { part: 'pendant'; power: number }
  | { part: 'bell'; topic: string }
  | { part: 'panel'; text: string; ink: string; topic: string }
  | { part: 'desk'; body: string }
  | { part: 'monitor'; text: string; glow: number }
  | { part: 'ceiling-panel'; glow: number }
  | { part: 'mug'; coffee: boolean }
  | { part: 'window'; panes: number; seed: number }
  | { part: 'skyline' | 'row'; seed: number }
  | { part: 'sofa'; seats: number }
  | { part: 'rug'; trim: string }
  | { part: 'footprint'; opacity: number; round: boolean }
  | { part: 'glass'; opacity: number }
  | { part: 'boards'; plank: boolean }
  | { part: 'tiled'; finish: Parameters<typeof office.tiled>[0] }
  | { part: 'model'; file: string }
  | { part: 'table' | 'chair' | 'plant' | 'lamp-spot' | 'keyboard' | 'bed' | 'door' | 'plaster'
      | 'box' | 'sphere' | 'cylinder' }
);
type Reaction = { topic: string; receive(value: Record<string, unknown>): void; tick?(dt: number): void };

function label(root: T.Group, text: string, ink: string, bg: string, w: number, h: number, y: number, z: number) {
  const map = sign([{ text, size: Math.min(h * .66, w / (.71 * Math.max(1, text.length))), color: ink, weight: 700 }],
    { width: w, height: h, background: bg, align: 'center', padding: h * .14 });
  return panel(root, map, w, h, 0, y, z, { glow: .32 });
}

function fit(group: T.Group, size: XYZ) {
  const bounds = new T.Box3().setFromObject(group);
  const extent = bounds.getSize(new T.Vector3());
  if (bounds.isEmpty() || !Number.isFinite(extent.length())) throw new Error('No drawable geometry in ' + group.name);
  const centre = bounds.getCenter(new T.Vector3());
  const offset = new T.Vector3(centre.x, bounds.min.y, centre.z);
  for (const child of group.children) child.position.sub(offset);
  group.scale.set(...size.map((n, i) => extent.getComponent(i) > 1e-6 ? n / extent.getComponent(i) : 1) as XYZ);
}

function draw(root: T.Group, p: Item, reactions: Reaction[], model?: T.Object3D) {
  const g = new T.Group();
  g.name = p.part;
  root.add(g);
  const paint = surface(p.color);
  const block = (w: number, h: number, d: number, x: number, y: number, z: number, mat: T.Material = paint) =>
    box(g, mat, w, h, d, x, y, z);
  const oval = (x: number, y: number, z: number, w: number, h: number, d: number, mat: T.Material = paint) => {
    const m = part(g, new T.SphereGeometry(.5, 24, 14), mat, x, y, z);
    m.scale.set(w, h, d);
    return m;
  };
  switch (p.part) {
    case 'counter':
      counter(g, { wide: 2.6, deep: 1.2, x: 0, z: 0, floor: -.75, body: paint, top: surface(p.top) });
      break;
    case 'shelf':
      shelves(g, { wide: 1.2, high: 1.6, deep: .32, x: 0, z: 0, floor: 0, rows: p.rows, wood: paint });
      break;
    case 'table':
    case 'chair': {
      const seat = p.part === 'chair' ? .5 : .95;
      box(g, paint, 1, .07, 1, 0, seat, 0, .02);
      for (const x of [-.42, .42]) for (const z of [-.42, .42]) block(.065, seat, .065, x, seat / 2, z);
      if (p.part === 'chair') block(1, .5, .08, 0, .75, -.46);
      break;
    }
    case 'panel':
    case 'sign': {
      const w = Math.max(.25, Math.min(24, p.size[0] / p.size[1]));
      block(w, 1, .05, 0, .5, 0, surface(p.ink));
      const face = label(g, p.text, p.ink, p.color, w * .97, .92, .5, .027);
      if (p.part === 'panel') {
        const material = face.material as T.MeshPhysicalMaterial;
        reactions.push({ topic: p.topic, receive(m) {
          const value = m.text ?? m.state;
          if (typeof value !== 'string') return;
          const text = value.slice(0, 48);
          const map = sign([{ text, size: Math.min(.6, w / (.75 * Math.max(1, text.length))), color: p.ink }],
            { width: w, height: 1, background: p.color, align: 'center', padding: .14 });
          material.map?.dispose();
          material.map = material.emissiveMap = map;
        } });
      }
      break;
    }
    case 'plant': plant(g, 0, 0, 0, 1.2, p.color); break;
    case 'pendant': pendant(g, 0, 0, 0, { shade: p.color, power: p.power }); break;
    case 'lamp-spot': box(g, paint, 1, .05, 1, 0, 0, 0, .024); break;
    case 'bell': {
      const dark = surface('#23364b');
      part(g, new T.CylinderGeometry(.1, .11, .025, 32), dark, 0, .013, 0);
      part(g, new T.SphereGeometry(.09, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2), paint, 0, .025, 0);
      const button = part(g, new T.CylinderGeometry(.018, .012, .025, 24), dark, 0, .123, 0);
      let press = 0;
      reactions.push({ topic: p.topic, receive(m) { if (m.pressed) press = .3; },
        tick(dt) {
          press = Math.max(0, press - dt);
          button.position.y = .1225 - .015 * Math.sin(Math.PI * press / .3);
        } });
      break;
    }
    case 'desk': {
      const body = surface(p.body);
      box(g, paint, 1.6, .05, .8, 0, .73, 0, .012);
      block(.055, .72, .74, -.75, .36, 0, body);
      block(.43, .72, .74, .55, .36, 0, body);
      for (let i = 0; i < 3; i++) {
        block(.39, .206, .02, .55, .13 + i * .225, .38);
        block(.13, .018, .025, .55, .18 + i * .225, .401, body);
      }
      break;
    }
    case 'monitor': {
      const screen = sign([{ text: p.text, color: '#ffffff', size: Math.min(.16, 1.25 / p.text.length) }],
        { width: 1.78, height: 1, background: p.color, align: 'center', padding: .37 });
      office.monitor(g, screen, 0, 0, 0, .6, p.glow);
      break;
    }
    case 'keyboard': {
      const keyboard = office.keyboard(g, 0, 0);
      keyboard.traverse(o => { if (o instanceof T.Mesh) o.material.color.multiply(paint.color); });
      break;
    }
    case 'mug': office.mug(g, 0, 0, p.color, p.coffee); break;
    case 'ceiling-panel': (office.ceilingPanel(g, 0, 0, 0).material as T.MeshBasicMaterial).color.copy(paint.color).multiplyScalar(p.glow); break;
    case 'window':
    case 'skyline': {
      const view = panel(g, office.skyline(p.seed), 1.6, 1.2, 0, .6, 0);
      if (p.part === 'window') {
        for (let i = 0; i <= p.panes; i++) block(.035, 1.23, .06, -.8 + i * 1.6 / p.panes, .6, .04);
        for (const y of [0, .74, 1.2]) block(1.65, .035, .065, 0, y, .04);
      } else (view.material as T.MeshPhysicalMaterial).color.copy(paint.color);
      break;
    }
    case 'door':
      block(.9, 2, .045, 0, 1, 0);
      for (const x of [-.47, .47]) block(.05, 2.05, .08, x, 1.025, 0, surface('#f7e5ce'));
      block(1, .055, .08, 0, 2.05, 0, surface('#f7e5ce'));
      oval(.34, 1, .05, .08, .08, .08, surface('#c99151', .3, .7));
      break;
    case 'sofa':
      box(g, paint, 2, .31, .9, 0, .18, 0, .06);
      for (const x of [-.91, .91]) box(g, paint, .18, .56, .9, x, .34, 0, .065);
      for (let i = 0; i < p.seats; i++) {
        const w = 1.64 / p.seats, x = -.82 + w * (i + .5);
        box(g, paint, w - .012, .16, .72, x, .4, .08, .055);
        box(g, paint, w - .012, .57, .22, x, .61, -.34, .065);
      }
      break;
    case 'bed':
      block(1.6, .28, 2, 0, .14, 0);
      block(1.6, .96, .1, 0, .48, -1);
      box(g, surface('#fff5dd'), 1.58, .22, 2, 0, .39, 0, .06);
      box(g, paint, 1.61, .12, 1.42, 0, .52, .31, .05);
      for (const x of [-.38, .38]) box(g, surface('#fffdf7'), .67, .16, .39, x, .56, -.68, .08);
      break;
    case 'rug':
      block(2, .01, 1.4, 0, 0, 0, surface(p.trim));
      block(1.91, .009, 1.31, 0, .006, 0);
      break;
    case 'row': shop.row(g, 0, 0, -.5, .5, [p.color, '#d7b581', '#9a6951'], [.12, .22, .18], p.seed); break;
    case 'footprint': {
      const shade = common.footprint(g, 1, 1, p.round, p.opacity);
      (shade.material as T.MeshBasicMaterial).color.copy(paint.color);
      break;
    }
    case 'glass':
      paint.transparent = true;
      paint.opacity = p.opacity;
      paint.depthWrite = false;
      block(1, 1, .01, 0, 0, 0);
      break;
    case 'plaster': paint.map = plaster(p.color); paint.color.set('#ffffff'); block(1, 1, .04, 0, 0, 0); break;
    case 'boards': paint.map = boards(p.color, p.plank); paint.color.set('#ffffff'); block(1, .04, 1, 0, 0, 0); break;
    case 'tiled': block(1, .04, 1, 0, 0, 0, office.tiled(p.finish, [1, 1], { color: p.color })); break;
    case 'box': block(1, 1, 1, 0, 0, 0); break;
    case 'sphere': oval(0, 0, 0, 1, 1, 1); break;
    case 'cylinder': part(g, new T.CylinderGeometry(.5, .5, 1, 32), paint, 0, 0, 0); break;
    case 'model': {
      if (!model) throw new Error('Missing model');
      model.traverse(child => {
        if (child instanceof T.Mesh) for (const material of [child.material].flat()) material.color?.multiply(paint.color);
      });
      g.add(model);
      break;
    }
    default: throw new Error('Unknown room part');
  }
  if (['plant', 'shelf', 'chair', 'table', 'desk', 'sofa'].includes(p.part)) merge(g);
  fit(g, p.size);
  g.rotation.y = T.MathUtils.degToRad(p.turn);
  g.position.set(...p.position);
  return g;
}

type Bounds = [number, number, number];
type Options = Record<string, unknown>;
type Palette = {
  world?: object; frame: object; max_parts: number; finishes: string[]; collisions: string[];
  shell: Record<string, Record<string, Bounds>>;
  shell_collision: Record<string, { thickness: number }>;
  parts: Record<string, { settings: Options; numbers: Record<string, Bounds | Bounds[]>;
    color: string; collision: string; limit: number }>;
};

const round = (n: number) => Math.round(n * 1e6) / 1e6;

// Collect in object space after the author has finished parenting, scaling and rotating.
// Strip only the world rotation, retaining the actual scale of each mesh.
function geometry(frame: object, changes: string[]) {
  // A builder may hide a variant or return an entirely different root.
  // Keep its adjustments with the object until we know what was drawn.
  const notes = new Map<T.Object3D, string[]>();
  const marks = new Map<T.Object3D, { shape: string; file?: string; mass?: number; id?: string }>();
  function solid(object: T.Object3D, shape = 'box', options: Options = {}) {
    const file = typeof options.file === 'string' ? options.file : undefined;
    if (!object?.isObject3D || !['box','sphere','cylinder','none','mesh'].includes(shape) || (shape === 'mesh' && !file)) {
      throw new Error('Use kit.solid(object, "box" | "sphere" | "cylinder") or kit.decor(object)');
    }
    const id = typeof options.id === 'string' ? options.id : undefined;
    if (options.id !== undefined && (!id || !/^[a-z][a-z0-9_-]{0,63}$/.test(id))) throw new Error('Use a lowercase body id');
    let mass: number | undefined;
    if (options.mass !== undefined) {
      if (!id || shape === 'none') throw new Error('Loose pieces need an id and a solid');
      const n = options.mass;
      mass = typeof n === 'number' && Number.isFinite(n) ? Math.min(5, Math.max(.005,n)) : .15;
      if (n !== mass) notes.set(object, [id + '.mass set to ' + mass]);
    }
    if (id) object.name = id;
    marks.set(object, { shape, file, id, mass });
    return object;
  }
  function report(root: T.Object3D, kitOnly = false) {
    const missing: string[] = [];
    const solids: object[] = [];
    // Marking a custom object alone used to silently omit it from both the
    // picture and the export. Only adopt unparented solids, never steal a child.
    for (const [object, mark] of marks) {
      if (mark.shape === 'none' || object === root) continue;
      const label = mark.id || object.name || object.type;
      if (!object.parent) {
        root.add(object);
        changes.push(label + ': added to kit.root. Use kit.root.add(mesh) in build().');
      }
      if (mark.mass !== undefined && object.parent !== root) {
        throw new Error(label + ': a loose body must be a direct child of kit.root. Add the complete group with kit.root.add(group).');
      }
    }
    const shown = new Set<T.Object3D>();
    const pivots: (() => void)[] = [];
    root.updateMatrixWorld(true);
    root.traverseVisible(object => {
      if (object instanceof T.Mesh && object.geometry.getAttribute('position')?.count) {
        for (let parent: T.Object3D | null = object; parent; parent = parent.parent) {
          if (notes.has(parent)) shown.add(parent);
          if (parent === root) break;
        }
      }
      const mark = marks.get(object);
      if (!mark) {
        if (kitOnly || !(object instanceof T.Mesh)) return;
        for (let parent = object.parent; parent; parent = parent.parent) if (marks.has(parent)) return;
        missing.push(object.name || object.geometry.type);
        return;
      }
      if (mark.shape === 'none') return;
      const q = object.getWorldQuaternion(new T.Quaternion()).normalize();
      const local = new T.Matrix4().makeRotationFromQuaternion(q.clone().invert());
      const bounds = new T.Box3();
      object.traverseVisible(child => {
        if (!(child instanceof T.Mesh)) return;
        const geo = child instanceof T.InstancedMesh ? child : child.geometry;
        if (!geo.boundingBox) geo.computeBoundingBox();
        if (geo.boundingBox) bounds.union(geo.boundingBox.clone().applyMatrix4(local.clone().multiply(child.matrixWorld)));
      });
      if (bounds.isEmpty()) {
        if (mark.mass !== undefined) throw new Error(mark.id + ': loose body contains no visible mesh');
        return;
      }
      const size = bounds.getSize(new T.Vector3()).toArray().map(round);
      const position = bounds.getCenter(new T.Vector3()).applyQuaternion(q).toArray().map(round);
      const turn = round(T.MathUtils.radToDeg(new T.Euler().setFromQuaternion(q, 'YXZ').y));
      const [w,h,d] = size;
      let shape = mark.shape;
      const name = object.name || (object instanceof T.Mesh ? object.geometry.type : object.type);
      if (shape === 'cylinder' && w !== d) {
        changes.push(name + ': cylinder exported as a box. Use equal X and Z diameters (got ' + w + ' and ' + d + ' m).');
        shape = 'box';
      }
      if (shape === 'sphere' && (w !== h || w !== d)) shape = 'box';
      if (mark.mass !== undefined && object.parent === root) {
        // Replay drives a direct child by its centre. Preserve the visible
        // transform when an author drew a loose mesh from its bottom.
        const centre = root.worldToLocal(bounds.getCenter(new T.Vector3()).applyQuaternion(q));
        if (object.position.distanceTo(centre) > .0001) {
          changes.push(name + ': moved the loose pivot to the bounds centre. Draw about the local origin.');
          pivots.push(() => {
            const pivot = new T.Group();
            pivot.name = name;
            pivot.position.copy(centre);
            pivot.quaternion.copy(object.quaternion);
            root.add(pivot);
            pivot.attach(object);
            marks.delete(object);
            marks.set(pivot, mark);
          });
        }
      }
      if (size.some(v => !Number.isFinite(v) || v <= 0)) {
        missing.push(name + ' (zero or invalid extent)');
        return;
      }
      solids.push({part:name, id:mark.id, mass:mark.mass, shape, position, size, turn,
        quaternion:q.toArray().map(round), file:mark.file});
    });
    for (const fix of pivots) fix();
    const visibleNotes = [...shown].flatMap(object => notes.get(object) ?? []);
    return {frame:{...frame, anchor:"centre"}, solids, missing, changes: [...changes, ...visibleNotes]};
  }
  return {notes, solid, decor: (object: T.Object3D) => solid(object, 'none'), report};
}

export function authorKit(ctx: RoomContext, palette: Palette) {
  const root = new T.Group();
  const changes: string[] = [];
  const {notes, solid, decor, report} = geometry(palette.frame, changes);
  const reactions: Reaction[] = [];

  let sky = '#ffeaca', view = {back:1.9, up:.24};
  let count = 0;
  const counts = new Map<string, number>();
  function limit(path: string, input: unknown, [min,max,initial]: Bounds, whole = false) {
    if (input === undefined) return initial;
    const n = typeof input === 'number' && Number.isFinite(input) ? input : initial;
    const value = Math.max(min, Math.min(max, whole ? Math.round(n) : n));
    if (value !== input) changes.push(path + ' set to ' + value);
    return value;
  }
  let outdoor: { down: number; horizon: string } | undefined;
  function outdoorSky(options: Options = {}) {
    if (outdoor) throw new Error('Use one kit.sky() per room.');
    const hex = (key: string, fallback: string) => {
      const value = options[key];
      if (typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value)) return value;
      if (value !== undefined) changes.push('sky.' + key + ' set to ' + fallback);
      return fallback;
    };
    const horizon = hex('horizon', '#ffc294');
    const top = new T.Color(hex('top', '#435689'));
    const edge = new T.Color(horizon);
    const below = new T.Color('#323048');
    outdoor = { down: limit('sky.down', options.down, [1.15, 1.65, 1.43]), horizon };
    const dome = new T.SphereGeometry(24, 64, 96);
    const vertices = dome.getAttribute('position');
    const colors = new Float32Array(vertices.count * 3);
    for (let i = 0; i < vertices.count; i++) {
      const y = vertices.getY(i) / 24;
      edge.clone().lerp(y < 0 ? below : top, 1 - Math.exp(-Math.abs(y) * 8)).toArray(colors, i * 3);
    }
    dome.setAttribute('color', new T.BufferAttribute(colors, 3));
    const skyMesh = new T.Mesh(dome, new T.MeshBasicMaterial({
      side: T.BackSide, vertexColors: true, toneMapped: false, fog: false, depthWrite: false,
    }));
    skyMesh.renderOrder = -100;
    skyMesh.name = 'outdoor-sky';
    root.add(skyMesh);
    return decor(skyMesh);
  }
  function room(options: Record<string, Options> = {}) {
    const get = (group: string, key: string) => limit(group+'.'+key, options[group]?.[key], palette.shell[group][key]);
    const width = get('floor','width'), depth = get('floor','depth'), y = get('floor','y'), height = get('walls','height');
    const slab = palette.shell_collision.floor.thickness, thick = palette.shell_collision.walls.thickness;
    sky = String(options.walls?.color ?? sky);
    view = {back:get('view','back'), up:get('view','up')};
    const wall = new T.MeshStandardMaterial({map: plaster(sky)});
    const ground = new T.MeshStandardMaterial({map: boards(String(options.floor?.color ?? '#ae7651'),true)});
    function slabBox(name: string, mat: T.Material, size: XYZ, centre: XYZ) {
      const piece = box(root, mat, ...size, ...centre);
      piece.name = name;
      solid(piece);
    }
    slabBox('floor',ground,[width,slab,depth],[0,y-slab/2,0]);
    slabBox('back',wall,[width,height,thick],[0,y+height/2,-(depth+thick)/2]);
    for (const side of [-1,1]) slabBox(side < 0 ? 'left' : 'right',wall,[thick,height,depth],[side*(width+thick)/2,y+height/2,0]);
    root.add(new T.HemisphereLight(String(options.light?.color ?? '#fff4df'),0x9e9fb0,get('light','intensity')));
  }

  function piece(name: string, options: Options = {}) {
    const meta = palette.parts[name];
    const used = counts.get(name) ?? 0;
    if (count >= palette.max_parts || used >= meta.limit) {
      changes.push(name + ' skipped at part limit');
      return new T.Group();
    }
    counts.set(name, used + 1);
    count++;
    const firstNote = changes.length;
    const path = name+'['+used+'].';
    const p: Options = {part:name};
    for (const [key, bounds] of Object.entries(meta.numbers)) {
      const value = options[key];
      if (typeof bounds[0] === 'number') {
        p[key] = limit(path+key, value, bounds as Bounds, ['rows','panes','seed','seats'].includes(key));
      } else {
        if (value !== undefined && (!Array.isArray(value) || value.length !== 3)) changes.push(path+key+' needs three values');
        p[key] = (bounds as Bounds[]).map((b,i) => limit(path+key+'['+i+']', Array.isArray(value) ? value[i] : undefined,b));
      }
    }
    for (const [key, fallback] of Object.entries({color:meta.color, ...meta.settings} as Options)) {
      const value = options[key] === undefined ? fallback : options[key];
      const valid = key === 'file' || (key === 'finish' ? palette.finishes.includes(String(value))
        : key === 'topic' || key === 'text' ? typeof value === 'string' && value.trim()
        : typeof fallback === 'boolean' ? typeof value === 'boolean'
        : typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value));
      p[key] = valid ? (key === 'text' ? String(value).slice(0,48) : value) : fallback;
      if (value !== p[key]) changes.push(path+key+' set to '+p[key]);
    }
    for (const key of Object.keys(options)) if (!Object.hasOwn(p,key) && !['collision','mass','id'].includes(key)) changes.push(path+key+' ignored');
    let shape = String(options.collision ?? meta.collision);
    if (!palette.collisions.includes(shape) || (shape === 'mesh' && name !== 'model')) {
      changes.push(path+'collision set to '+meta.collision);
      shape = meta.collision;
    }
    const adjustments = changes.splice(firstNote);
    function place(model?: T.Object3D) {
      const group = draw(root, p as Item, reactions, model);
      // Authoring uses the bottom centre. MuJoCo and replay both move a
      // direct child about its centre, so keep the fitted model inside it.
      const pivot = new T.Group();
      pivot.name = name;
      pivot.position.copy(group.position);
      const half = (p.size as XYZ)[1] / 2;
      pivot.position.y += half;
      pivot.quaternion.copy(group.quaternion);
      group.position.set(0,-half,0);
      group.quaternion.identity();
      pivot.add(group);
      root.add(pivot);
      solid(pivot,shape,{...options, file:shape === 'mesh' ? 'room/'+p.file : undefined});
      if (adjustments.length) notes.set(pivot, [...adjustments, ...notes.get(pivot) ?? []]);
      return pivot;
    }
    if (name !== 'model') return place();
    if (typeof p.file !== 'string' || !/^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*\.glb$/.test(p.file)) {
      throw new Error('Use kit.model({file:"prop.glb"}) with a local GLB under room/');
    }
    return ctx.loader.loadAsync('/mirror/rooms/'+encodeURIComponent(p.file)).then(model => place(model.scene));
  }
  const pieces = Object.fromEntries(Object.keys(palette.parts).map(name => [
    name.replace(/-([a-z])/g, (_, c: string) => c.toUpperCase()), (options: Options) => piece(name,options),
  ]));
  const kit = {
    ...pieces, root, room, sky: outdoorSky, solid, decor,
    common, office, shop, characterModel, clone, world: palette.world,
    finish(extra: Partial<RoomBuild> = {}): RoomBuild {
      const base = extra.view ?? view;
      const framing = outdoor ? {
        ...base, back: Math.max(2.2, base.back),
        overview: { x: -.2, z: -.2, azimuth: -.12, ...extra.view?.overview, down: outdoor.down },
      } : base;
      return {
        ...extra, sky: outdoor?.horizon ?? extra.sky ?? sky, view: framing, root,
        quality(level) { extra.quality?.(level); },
        topics: [...new Set([...reactions.map(r => r.topic), ...(extra.topics ?? [])])],
        onTopic(topic, message) {
          if (message && typeof message === 'object') {
            for (const r of reactions) if (topic === r.topic) r.receive(message as Record<string, unknown>);
          }
          extra.onTopic?.(topic, message);
        },
        update(t, dt) {
          for (const r of reactions) r.tick?.(dt);
          extra.update?.(t,dt);
        },
        dispose() {
          extra.dispose?.();
          release(root);
        },
      };
    },
  };
  return {kit,report,changes};
}
