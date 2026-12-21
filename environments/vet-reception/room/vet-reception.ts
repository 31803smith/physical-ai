// The front desk of a small-animal clinic, on a bright, calm morning. The robot stands on the white counter by the
// phone; the appointments screen is on the wall behind, a waiting bench with a cat carrier on it and a pet basket on
// the right, a shelf of pet food and leaflets on the left, the exam room's door on the left wall, a weighing scale on
// the floor by the counter. Metres, the counter's top at y = 0.
import * as T from 'three';
import type { RoomBuild, RoomContext } from './index';
import { box, merge, panel, part, release, sign, surface } from './kit';
import { counter, outside, painted, plant, room, row, seeded, shelves } from './counter-kit';

const FLOOR = -1.02;
const BACK = -2.5;

/** The appointments screen, as the room's tests may read it. */
export const APPOINTMENTS = [['10:30', 'Max', 'dog · vaccine'], ['10:45', 'Max', 'cat · check-up'], ['11:00', 'Bella', 'dog · limping'], ['11:15', 'Mochi', 'cat · nail trim']];

function garden() {
  return outside(['#bfe0f2', '#f3f7ee'], c => {
    c.filter = 'blur(8px)';
    const rnd = seeded(9);
    for (let i = 0; i < 14; i++) {
      c.fillStyle = ['#8fbf86', '#a9cf93', '#6fa274'][i % 3];
      c.beginPath();
      c.ellipse(i * 40, 360 + rnd() * 40, 60, 110, 0, 0, Math.PI * 2);
      c.fill();
    }
  });
}

function screen() {
  return painted(640, 360, c => {
    c.fillStyle = '#0f2a26';
    c.fillRect(0, 0, 640, 360);
    c.fillStyle = '#3f8f7a';
    c.fillRect(0, 0, 640, 64);
    c.fillStyle = '#f4fbf8';
    c.font = '700 34px Inter, "Helvetica Neue", Arial, sans-serif';
    c.fillText('Mon 21 Dec', 28, 44);
    c.font = '500 24px Inter, "Helvetica Neue", Arial, sans-serif';
    c.textAlign = 'right';
    c.fillText('Dr Ade', 612, 42);
    c.textAlign = 'left';
    APPOINTMENTS.forEach(([at, who, why], i) => {
      const y = 116 + i * 66;
      c.fillStyle = i === 0 ? '#bff0de' : '#e6f2ee';
      c.font = '600 28px Inter, "Helvetica Neue", Arial, sans-serif';
      c.fillText(at, 28, y);
      c.fillText(who, 150, y);
      c.fillStyle = '#8fb8ad';
      c.font = '400 24px Inter, "Helvetica Neue", Arial, sans-serif';
      c.fillText(why, 330, y);
    });
  });
}

function pawPoster() {
  return painted(400, 560, c => {
    c.fillStyle = '#f7efe1';
    c.fillRect(0, 0, 400, 560);
    c.fillStyle = '#3f8f7a';
    const paw = (x: number, y: number, s: number) => {
      c.beginPath(); c.ellipse(x, y, 34 * s, 28 * s, 0, 0, Math.PI * 2); c.fill();
      for (const [dx, dy] of [[-34, -40], [-12, -56], [12, -56], [34, -40]]) { c.beginPath(); c.ellipse(x + dx * s, y + dy * s, 11 * s, 14 * s, 0, 0, Math.PI * 2); c.fill(); }
    };
    paw(200, 210, 2.2);
    c.font = '700 44px Inter, "Helvetica Neue", Arial, sans-serif';
    c.textAlign = 'center';
    c.fillText('Happy paws', 200, 400);
    c.fillStyle = '#5b6b66';
    c.font = '400 24px Inter, "Helvetica Neue", Arial, sans-serif';
    c.fillText('Check-ups every 6 months', 200, 450);
  });
}

export async function build(ctx: RoomContext): Promise<RoomBuild> {
  const root = new T.Group();
  root.name = 'vet-reception';
  room(root, { wide: 6, deep: 5, high: 3, floor: FLOOR, wall: '#eef3ef', ground: '#c9b99a', accent: '#3f8f7a', plank: false,
    window: { z: -0.9, wide: 1.8, panes: 3, outside: garden() }, doors: [{ side: -1, z: 1.4, color: '#3f8f7a' }] });

  // The counter: white laminate, a teal front with the clinic's name.
  const white = new T.MeshPhysicalMaterial({ color: '#f6f7f5', roughness: 0.35, clearcoat: 0.4 });
  const front = new T.MeshPhysicalMaterial({ map: sign([{ text: 'Paws & Claws', size: 0.12, weight: 700, color: '#ffffff' },
    { text: 'veterinary clinic', size: 0.055, color: '#d8efe8' }], { width: 1.5, height: 0.6, background: '#3f8f7a', padding: 0.14, align: 'center' }), roughness: 0.5 });
  counter(root, { wide: 1.6, deep: 0.6, x: 0, z: -0.1, floor: FLOOR, body: white, top: white, front, kick: '#2f6f5f' });

  // The desk phone.
  const dark = surface('#2b2f31', 0.45);
  const phone = new T.Group();
  phone.position.set(0.34, 0, -0.3);
  phone.rotation.y = -0.25;
  box(phone, dark, 0.2, 0.04, 0.16, 0, 0.02, 0, 0.012).rotation.x = -0.12;
  box(phone, dark, 0.2, 0.035, 0.05, 0, 0.055, -0.045, 0.015);
  box(phone, surface('#9fd3c7', 0.3), 0.06, 0.002, 0.03, 0.05, 0.043, 0.02);
  for (let i = 0; i < 9; i++) box(phone, surface('#e9ecea', 0.4), 0.018, 0.004, 0.014, -0.06 + (i % 3) * 0.025, 0.042, 0.0 + Math.floor(i / 3) * 0.02);
  root.add(phone);
  // A pot of pens and a little stack of forms.
  part(root, new T.CylinderGeometry(0.03, 0.028, 0.08, 16), surface('#3f8f7a', 0.5), 0.62, 0.04, -0.25);
  for (let i = 0; i < 4; i++) part(root, new T.CylinderGeometry(0.004, 0.004, 0.13, 6), surface(['#222', '#2a6fd1', '#d34a2a', '#222'][i], 0.4), 0.61 + (i % 2) * 0.015, 0.1, -0.255 + (i - 1.5) * 0.01).rotation.z = (i - 1.5) * 0.12;
  box(root, surface('#ffffff', 0.85), 0.21, 0.012, 0.29, 0.1, 0.006, 0.05).rotation.y = 0.1;

  // The appointments screen behind the desk, and the paw-print poster.
  box(root, surface('#1a1d1e', 0.35), 0.86, 0.5, 0.04, 0.2, 0.55, BACK + 0.04, 0.01);
  panel(root, screen(), 0.8, 0.45, 0.2, 0.55, BACK + 0.065, { glow: 0.7, roughness: 0.3 });
  panel(root, pawPoster(), 0.5, 0.7, 1.4, 0.5, BACK + 0.01);

  // The waiting bench, a cat carrier on it; a pet basket by it.
  const teal = surface('#3f8f7a', 0.5), steel = surface('#c9cdd2', 0.3, 0.8);
  box(root, teal, 1.3, 0.06, 0.42, 1.75, FLOOR + 0.44, -0.55, 0.02);
  box(root, teal, 1.3, 0.38, 0.05, 1.75, FLOOR + 0.7, -0.78, 0.02).rotation.x = -0.12;
  for (const dx of [-0.55, 0.55]) for (const dz of [-0.15, 0.15]) box(root, steel, 0.03, 0.41, 0.03, 1.75 + dx, FLOOR + 0.205, -0.55 + dz);
  const carrier = new T.Group();
  carrier.position.set(2.05, FLOOR + 0.47, -0.55);
  carrier.rotation.y = -0.4;
  box(carrier, surface('#e9e4da', 0.5), 0.42, 0.26, 0.3, 0, 0.13, 0, 0.04);
  const grille = box(carrier, surface('#555', 0.4, 0.6), 0.005, 0.18, 0.22, 0.212, 0.13, 0);
  grille.castShadow = false;
  part(carrier, new T.TorusGeometry(0.07, 0.01, 8, 20, Math.PI), surface('#3f8f7a', 0.5), 0, 0.26, 0);
  root.add(carrier);
  const wicker = new T.MeshPhysicalMaterial({ color: '#b99363', roughness: 0.85 });
  part(root, new T.CylinderGeometry(0.3, 0.26, 0.18, 28, 1, true), wicker, 1.2, FLOOR + 0.09, -0.2).material.side = T.DoubleSide;
  part(root, new T.CylinderGeometry(0.27, 0.27, 0.06, 28), surface('#c96f6f', 0.9), 1.2, FLOOR + 0.05, -0.2);

  // The weighing scale on the floor by the counter.
  box(root, surface('#dfe3e1', 0.4), 0.6, 0.05, 0.45, 1.0, FLOOR + 0.025, 0.55, 0.01);
  box(root, surface('#2b2f31', 0.5), 0.56, 0.004, 0.41, 1.0, FLOOR + 0.052, 0.55);
  box(root, surface('#1a1d1e', 0.4), 0.12, 0.05, 0.02, 1.0, FLOOR + 0.06, 0.32);
  panel(root, sign([{ text: '0.0 kg', size: 0.02, weight: 600, color: '#9fe3c9' }], { width: 0.1, height: 0.035, background: '#0f2a26', padding: 0.006 }), 0.09, 0.03, 1.0, FLOOR + 0.06, 0.331, { glow: 0.8 });

  // The shelf of pet food and leaflets on the left.
  const ash = new T.MeshPhysicalMaterial({ color: '#d7c7ad', roughness: 0.6 });
  const tops = shelves(root, { x: -1.4, z: -1.6, wide: 1.1, high: 1.6, rows: 4, floor: FLOOR, wood: ash });
  row(root, tops[0], -1.6, -1.9, -0.9, ['#d9822b', '#3f8f7a', '#c94f4f'], [0.2, 0.3, 0.12], 51);
  row(root, tops[1], -1.6, -1.9, -0.9, ['#e8c24a', '#7aa6d9', '#e8c24a', '#d9822b'], [0.1, 0.16, 0.08], 53);
  row(root, tops[2], -1.6, -1.9, -0.9, ['#f4f4f2', '#cfe8e0', '#fbe3cf', '#f4f4f2'], [0.08, 0.2, 0.015], 57);
  row(root, tops[3], -1.6, -1.9, -0.9, ['#3f8f7a', '#f4f4f2'], [0.12, 0.08, 0.12], 59);

  plant(root, 2.4, -1.6, FLOOR, 1.4, '#e8e2d6');

  // Soft ceiling panels.
  const glow = new T.MeshBasicMaterial({ color: new T.Color('#fffaf0').multiplyScalar(1.6) });
  for (const x of [-1.2, 1.2]) box(root, glow, 1.0, 0.02, 0.5, x, FLOOR + 2.98, -0.4).castShadow = false;
  const fill = new T.PointLight('#fff8ec', ctx.hdr ? 1.4 : 0.9, 6, 2);
  fill.position.set(0.4, FLOOR + 2.6, 0.2);
  root.add(fill);

  merge(root, []);
  return {
    root,
    sky: '#eef3ef',
    exposure: 0.92,
    environment: { url: '/mirror/rooms/vet-reception.hdr', intensity: 0.5, rotation: 0.8 },
    sun: { color: '#fff6e8', intensity: 9, position: [-4, 2.4, -0.6], target: [0.1, 0, -0.2], angle: 0.32, penumbra: 0.6, panes: true },
    quality(level) {
      fill.visible = level !== 'low';
    },
    dispose() {
      release(root);
    },
  };
}
