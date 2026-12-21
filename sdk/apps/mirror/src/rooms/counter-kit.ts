// What the repair shop and the vet reception are built of: the room itself (floor, walls, a window on the
// left), the counter the robot stands on, and a few things any room has. Code only: no art pack, so nothing of a room
// is fetched but its own file. Metres, the counter's top at y = 0, the robot at about (-0.42, 0, -0.1).
import * as T from 'three';
import { box, part, surface } from './kit';

/** A canvas made into a texture, drawn by `draw` on a `w` by `h` canvas. */
export function painted(w: number, h: number, draw: (c: CanvasRenderingContext2D) => void, repeat?: [number, number]) {
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  draw(canvas.getContext('2d')!);
  const map = new T.CanvasTexture(canvas);
  map.colorSpace = T.SRGBColorSpace;
  map.anisotropy = 8;
  if (repeat) {
    map.wrapS = map.wrapT = T.RepeatWrapping;
    map.repeat.set(...repeat);
  }
  return map;
}

/** The same random numbers every time, so a room is drawn the same for everyone. */
export function seeded(seed: number) {
  let s = seed;
  return () => (s = (s * 16807) % 2147483647) / 2147483647;
}

/** Boards, or tiles, a little uneven in tone: `tone` the floor's own colour. */
export function boards(tone: string, plank: boolean) {
  const rnd = seeded(7);
  return painted(512, 512, c => {
    c.fillStyle = tone;
    c.fillRect(0, 0, 512, 512);
    const rows = plank ? 8 : 4;
    for (let r = 0; r < rows; r++) {
      const h = 512 / rows;
      for (let x = plank ? -rnd() * 300 : 0; x < 512; x += plank ? 260 + rnd() * 200 : 128) {
        c.fillStyle = `rgba(${rnd() < 0.5 ? '0,0,0' : '255,255,255'},${0.03 + rnd() * 0.06})`;
        c.fillRect(x, r * h, plank ? 520 : 128, h);
        c.fillStyle = 'rgba(0,0,0,.28)';
        c.fillRect(x, r * h, 2, h);
      }
      c.fillStyle = 'rgba(0,0,0,.3)';
      c.fillRect(0, r * h, 512, 2);
      if (plank) for (let i = 0; i < 18; i++) {                         // (the grain)
        c.fillStyle = `rgba(40,25,10,${0.04 + rnd() * 0.06})`;
        c.fillRect(rnd() * 512, r * h + rnd() * h, 40 + rnd() * 140, 1.5);
      }
    }
  }, plank ? [3, 3] : [4, 4]);
}

/** Plaster: its colour, faintly mottled. */
export function plaster(tone: string) {
  const rnd = seeded(3);
  return painted(256, 256, c => {
    c.fillStyle = tone;
    c.fillRect(0, 0, 256, 256);
    c.filter = 'blur(6px)';
    for (let i = 0; i < 60; i++) {
      c.fillStyle = `rgba(${rnd() < 0.5 ? '90,70,50' : '255,255,255'},${0.02 + rnd() * 0.04})`;
      c.beginPath();
      c.arc(rnd() * 256, rnd() * 256, 10 + rnd() * 30, 0, Math.PI * 2);
      c.fill();
    }
  }, [4, 2]);
}

export type Shell = {
  wide: number; deep: number; high: number; floor: number;
  /** Colours: the walls, the floor, the room's accent (a skirting, a door). */
  wall: string; ground: string; accent: string;
  /** Planks (true) or vinyl tiles. */
  plank: boolean;
  /** The window on the left wall: its middle along the wall (z), its panes, and what shows through it. */
  window: { z: number; wide: number; panes: number; outside: T.Texture };
  /** A door: on the left or right wall, its middle along it (z). */
  doors?: { side: -1 | 1; z: number; color?: string }[];
};

/** The room: floor, back, left and right walls, a skirting in the accent colour, the window on the left. */
export function room(root: T.Object3D, s: Shell) {
  const back = -s.deep / 2, left = -s.wide / 2, right = s.wide / 2, mid = s.floor + s.high / 2;
  const floor = new T.MeshPhysicalMaterial({ map: boards(s.ground, s.plank), roughness: s.plank ? 0.7 : 0.45, clearcoat: s.plank ? 0 : 0.25 });
  box(root, floor, s.wide + 0.2, 0.04, s.deep + 4, 0, s.floor - 0.02, 1).castShadow = false;
  const walls = new T.MeshPhysicalMaterial({ map: plaster(s.wall), roughness: 0.92 });
  box(root, walls, s.wide + 0.2, s.high, 0.08, 0, mid, back - 0.04).castShadow = false;
  box(root, walls, 0.08, s.high, s.deep + 4, right + 0.04, mid, 1).castShadow = false;
  const accent = surface(s.accent, 0.55);
  box(root, accent, s.wide, 0.1, 0.02, 0, s.floor + 0.05, back + 0.01);
  box(root, accent, 0.02, 0.1, s.deep + 4, right - 0.01, s.floor + 0.05, 1);
  // The left wall, around its window: below it, above it, and either side.
  const { z, wide, panes, outside } = s.window, sill = s.floor + 0.9, top = s.floor + 2.4, depth = s.deep + 4;
  const near = 1 + depth / 2, far = 1 - depth / 2;
  box(root, walls, 0.08, sill - s.floor, depth, left - 0.04, (s.floor + sill) / 2, 1).castShadow = false;
  box(root, walls, 0.08, s.floor + s.high - top, depth, left - 0.04, (top + s.floor + s.high) / 2, 1).castShadow = false;
  box(root, walls, 0.08, top - sill, z - wide / 2 - far, left - 0.04, (sill + top) / 2, (far + z - wide / 2) / 2).castShadow = false;
  box(root, walls, 0.08, top - sill, near - z - wide / 2, left - 0.04, (sill + top) / 2, (near + z + wide / 2) / 2).castShadow = false;
  box(root, accent, 0.02, 0.1, depth, left + 0.01, s.floor + 0.05, 1);
  const view = part(root, new T.PlaneGeometry(wide, top - sill), new T.MeshBasicMaterial({ map: outside }), left - 0.3, (sill + top) / 2, z);
  view.rotation.y = Math.PI / 2;
  view.castShadow = view.receiveShadow = false;
  const frame = surface('#f4f0e8', 0.5);
  for (let i = 0; i <= panes; i++) box(root, frame, 0.06, top - sill, 0.05, left, (sill + top) / 2, z - wide / 2 + (i * wide) / panes);
  box(root, frame, 0.06, 0.05, wide, left, sill, z);
  box(root, frame, 0.06, 0.05, wide, left, top, z);
  box(root, frame, 0.04, 0.04, wide, left, (sill + top) / 2 + 0.25, z);
  box(root, frame, 0.18, 0.03, wide + 0.1, left + 0.08, sill - 0.01, z);     // (the sill)
  for (const door of s.doors ?? []) {
    const x = door.side * (s.wide / 2) - door.side * 0.03;
    const leaf = box(root, surface(door.color ?? s.accent, 0.5), 0.04, 2.05, 0.9, x, s.floor + 1.025, door.z);
    leaf.castShadow = false;
    for (const dz of [-0.48, 0.48]) box(root, frame, 0.06, 2.12, 0.06, x, s.floor + 1.06, door.z + dz);
    box(root, frame, 0.06, 0.06, 1.02, x, s.floor + 2.12, door.z);
    part(root, new T.SphereGeometry(0.03, 12, 10), surface('#c9a256', 0.3, 1), x - door.side * 0.04, s.floor + 1.0, door.z + 0.34);
  }
}

/** A sky and the street or garden outside a window: `sky` top to bottom, then soft shapes (trees or houses) along it. */
export function outside(sky: [string, string], shapes: (c: CanvasRenderingContext2D) => void) {
  return painted(512, 512, c => {
    const g = c.createLinearGradient(0, 0, 0, 512);
    g.addColorStop(0, sky[0]);
    g.addColorStop(0.8, sky[1]);
    c.fillStyle = g;
    c.fillRect(0, 0, 512, 512);
    shapes(c);
  });
}

/** The counter the robot stands on: `wide` by `deep`, its top at y = 0, down to the floor; a front panel facing the
    people (+z) and a top of its own colour. Centred on (x, z). */
export function counter(root: T.Object3D, o: { wide: number; deep: number; x: number; z: number; floor: number;
                                               body: T.Material; top: T.Material; front?: T.Material; kick?: string }) {
  box(root, o.top, o.wide + 0.04, 0.04, o.deep + 0.04, o.x, -0.02, o.z, 0.008);
  box(root, o.body, o.wide, -o.floor - 0.04, o.deep - 0.06, o.x, (o.floor - 0.04) / 2, o.z - 0.02);
  if (o.front) box(root, o.front, o.wide - 0.04, -o.floor - 0.2, 0.02, o.x, (o.floor - 0.04) / 2 + 0.04, o.z + o.deep / 2 - 0.04);
  box(root, surface(o.kick ?? '#2a2522', 0.8), o.wide - 0.06, 0.1, o.deep - 0.1, o.x, o.floor + 0.05, o.z - 0.04);
}

/** A potted plant, its pot standing on the floor at (x, z), `tall` metres in all. */
export function plant(root: T.Object3D, x: number, z: number, floor: number, tall = 1.2, pot = '#c4572f') {
  const rnd = seeded(Math.round((x + 9) * 100 + z * 10));
  part(root, new T.CylinderGeometry(0.17, 0.13, 0.32, 24), surface(pot, 0.75), x, floor + 0.16, z);
  part(root, new T.CylinderGeometry(0.155, 0.155, 0.02, 24), surface('#3b2a1e', 1), x, floor + 0.31, z);
  const leaf = new T.MeshPhysicalMaterial({ color: '#4f7a3a', roughness: 0.6, side: T.DoubleSide, sheen: 0.4 });
  for (let i = 0; i < 16; i++) {
    const up = 0.35 + rnd() * (tall - 0.55), turn = rnd() * Math.PI * 2, out = 0.06 + rnd() * 0.22;
    const one = part(root, new T.SphereGeometry(0.09 + rnd() * 0.05, 10, 8), leaf, x + Math.cos(turn) * out, floor + up, z + Math.sin(turn) * out);
    one.scale.set(1.4, 0.35, 0.7);
    one.rotation.set(rnd() - 0.5, turn, 0.4 * (rnd() - 0.5));
    part(root, new T.CylinderGeometry(0.006, 0.006, up - 0.3, 5), surface('#5d6b33', 0.8), x + Math.cos(turn) * out * 0.5, floor + 0.3 + (up - 0.3) / 2, z + Math.sin(turn) * out * 0.5);
  }
}

/** Open shelves against the back wall: `wide` by `high`, `rows` boards, centred on (x, z); returns each board's top y. */
export function shelves(root: T.Object3D, o: { x: number; z: number; wide: number; high: number; deep?: number; rows: number;
                                               floor: number; wood: T.Material }) {
  const deep = o.deep ?? 0.32, tops: number[] = [];
  for (const side of [-1, 1]) box(root, o.wood, 0.03, o.high, deep, o.x + side * (o.wide / 2 - 0.015), o.floor + o.high / 2, o.z);
  for (let i = 0; i < o.rows; i++) {
    const y = o.floor + 0.08 + (i * (o.high - 0.12)) / (o.rows - 1);
    box(root, o.wood, o.wide, 0.025, deep, o.x, y, o.z);
    tops.push(y + 0.0125);
  }
  box(root, o.wood, o.wide, o.high, 0.012, o.x, o.floor + o.high / 2, o.z - deep / 2 + 0.006);
  return tops;
}

/** A row of small things on a shelf at `y` from x0 to x1: boxes of given colours, a little uneven in size. */
export function row(root: T.Object3D, y: number, z: number, x0: number, x1: number, colours: string[], size: [number, number, number], seed: number) {
  const rnd = seeded(seed);
  let x = x0;
  for (let i = 0; x < x1; i++) {
    const w = size[0] * (0.8 + rnd() * 0.4), h = size[1] * (0.8 + rnd() * 0.4);
    if (x + w > x1) break;
    box(root, surface(colours[i % colours.length], 0.55), w, h, size[2], x + w / 2, y + h / 2, z, Math.min(w, h) * 0.08);
    x += w + 0.012 + rnd() * 0.02;
  }
}
