// Repair & Co, a little phone and camera repair shop in Madrid, in the afternoon. The robot stands on the counter by the
// till and the bell; a repair tray with a phone opened up, tickets on a spike, the hand-lettered price board on the back
// wall, open shelves of cases and cables on the left, a plant by the right wall, the window on the left. Metres, the counter's top at y = 0.
import * as T from 'three';
import type { RoomBuild, RoomContext } from './index';
import { box, merge, panel, part, pendant, release, sign, surface } from './kit';
import { counter, outside, painted, plant, room, row, seeded, shelves } from './counter-kit';

const FLOOR = -1.02;
const BACK = -2.5;

/** The price board, as the room's tests may read it. */
export const PRICES = [['Phone screen', '79 €', '45 min'], ['Phone battery', '49 €', '30 min'], ['Camera lens', '120 €', '3 days'],
  ['Tablet screen', '110 €', '90 min'], ['Laptop keyboard', '95 €', '2 days']];
/** The card on the shelves: what's for sale. */
export const FOR_SALE = [['Case', '15 €'], ['Charger', '22 €'], ['Cable', '9 €'], ['Screen protector', '12 €']];

function chalkboard() {
  return painted(768, 512, c => {
    c.fillStyle = '#26302b';
    c.fillRect(0, 0, 768, 512);
    c.filter = 'blur(10px)';
    const rnd = seeded(11);
    for (let i = 0; i < 26; i++) {                         // (old chalk, rubbed out)
      c.fillStyle = `rgba(230,230,220,${0.03 + rnd() * 0.04})`;
      c.fillRect(rnd() * 700, rnd() * 470, 80 + rnd() * 200, 18 + rnd() * 30);
    }
    c.filter = 'none';
    c.fillStyle = '#f1ede2';
    c.font = '700 54px "Comic Sans MS", "Chalkboard SE", "Marker Felt", cursive';
    c.fillText('REPAIRS', 40, 78);
    c.fillStyle = '#e8b04a';
    c.font = '600 30px "Chalkboard SE", "Marker Felt", cursive';
    c.fillText('while you wait', 300, 76);
    c.font = '500 34px "Chalkboard SE", "Marker Felt", cursive';
    PRICES.forEach(([what, price, takes], i) => {
      const y = 158 + i * 66;
      c.fillStyle = '#f1ede2';
      c.fillText(what, 44, y);
      c.textAlign = 'right';
      c.fillStyle = '#9fd3c7';
      c.fillText(price, 560, y);
      c.fillStyle = '#e8b04a';
      c.font = '500 28px "Chalkboard SE", "Marker Felt", cursive';
      c.fillText(takes, 728, y);
      c.font = '500 34px "Chalkboard SE", "Marker Felt", cursive';
      c.textAlign = 'left';
      c.fillStyle = 'rgba(241,237,226,.3)';
      const from = 44 + c.measureText(what).width + 14;
      c.fillRect(from, y - 8, 560 - c.measureText(price).width - 14 - from, 2);
    });
  });
}

function street() {
  return outside(['#9cc4e4', '#f6e6c8'], c => {
    // Madrid across the street: warm fronts, iron balconies, the afternoon on them.
    const rnd = seeded(5);
    for (let i = 0; i < 6; i++) {
      const x = i * 92 - 20, top = 120 + rnd() * 60;
      c.fillStyle = ['#d9a777', '#e3c39b', '#c98f68', '#e8d3b0'][i % 4];
      c.fillRect(x, top, 96, 512 - top);
      for (let r = 0; r < 4; r++) for (let k = 0; k < 2; k++) {
        c.fillStyle = '#4c3a30';
        c.fillRect(x + 16 + k * 42, top + 30 + r * 80, 22, 44);
        c.fillStyle = '#2b2622';
        c.fillRect(x + 10 + k * 42, top + 70 + r * 80, 34, 4);
      }
    }
  });
}

export async function build(_ctx: RoomContext): Promise<RoomBuild> {
  const root = new T.Group();
  root.name = 'repair-shop';
  room(root, { wide: 6, deep: 5, high: 3, floor: FLOOR, wall: '#efe6da', ground: '#7d6e5e', accent: '#c4572f', plank: true,
    window: { z: 0.4, wide: 2.2, panes: 4, outside: street() }, doors: [{ side: 1, z: 2.0, color: '#c4572f' }] });

  // The counter: dark wood, a scuffed top, a terracotta front with the shop's name.
  const wood = new T.MeshPhysicalMaterial({ color: '#4a3326', roughness: 0.55, clearcoat: 0.2 });
  const top = new T.MeshPhysicalMaterial({ map: painted(512, 256, c => {
    c.fillStyle = '#5a3f2e';
    c.fillRect(0, 0, 512, 256);
    const rnd = seeded(19);
    for (let i = 0; i < 90; i++) {
      c.strokeStyle = `rgba(${rnd() < 0.6 ? '200,170,140' : '20,10,5'},${0.05 + rnd() * 0.12})`;
      c.lineWidth = 0.8 + rnd();
      c.beginPath();
      const x = rnd() * 512, y = rnd() * 256;
      c.moveTo(x, y);
      c.lineTo(x + (rnd() - 0.5) * 60, y + (rnd() - 0.5) * 14);
      c.stroke();
    }
  }), roughness: 0.48, clearcoat: 0.3, clearcoatRoughness: 0.5 });
  const front = new T.MeshPhysicalMaterial({ map: sign([{ text: 'Repair & Co', size: 0.11, weight: 700, color: '#fbf3e6', font: 'Georgia, serif' },
    { text: 'móviles · cámaras · tablets', size: 0.05, color: '#fbe3cf' }], { width: 1.5, height: 0.6, background: '#c4572f', padding: 0.14, align: 'center' }), roughness: 0.6 });
  counter(root, { wide: 1.6, deep: 0.6, x: 0, z: -0.1, floor: FLOOR, body: wood, top, front });

  // The till: small and brass, its drawer to the back.
  const brass = new T.MeshPhysicalMaterial({ color: '#b8924f', roughness: 0.32, metalness: 1 });
  const till = new T.Group();
  till.position.set(0.36, 0, -0.28);
  till.rotation.y = 0.15;
  box(till, brass, 0.3, 0.08, 0.26, 0, 0.04, 0, 0.01);
  const slope = box(till, brass, 0.26, 0.1, 0.16, 0, 0.12, -0.02, 0.01);
  slope.rotation.x = -0.5;
  for (let i = 0; i < 12; i++) part(till, new T.CylinderGeometry(0.009, 0.009, 0.012, 10), surface(i % 4 === 3 ? '#c4572f' : '#f2ead8', 0.4), -0.08 + (i % 4) * 0.053, 0.15 + 0.012 * Math.floor(i / 4), 0.015 + 0.03 * Math.floor(i / 4)).rotation.x = -0.5;
  box(till, surface('#e9e2cf', 0.5), 0.16, 0.05, 0.01, 0, 0.21, -0.07);                  // (the price shown on top)
  root.add(till);

  // The counter bell.
  part(root, new T.CylinderGeometry(0.05, 0.05, 0.012, 24), surface('#2a2420', 0.4), -0.3, 0.006, -0.25);
  const dome = part(root, new T.SphereGeometry(0.042, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), brass, -0.3, 0.012, -0.25);
  dome.scale.y = 0.85;
  part(root, new T.CylinderGeometry(0.006, 0.006, 0.02, 8), brass, -0.3, 0.056, -0.25);

  // The repair tray: a phone opened up, its back beside it, a little screwdriver set.
  const tray = new T.Group();
  tray.position.set(0.05, 0, 0.08);
  tray.rotation.y = -0.2;
  box(tray, surface('#2f6b5e', 0.8), 0.34, 0.008, 0.24, 0, 0.004, 0);
  box(tray, surface('#1d1f22', 0.3), 0.075, 0.008, 0.155, -0.06, 0.012, 0, 0.004);
  box(tray, surface('#3a7f3a', 0.6), 0.064, 0.002, 0.142, -0.06, 0.017, 0);              // (its board)
  for (const [x, z, w, d, colour] of [[-0.07, -0.03, 0.02, 0.03, '#b8b8b8'], [-0.05, 0.03, 0.025, 0.05, '#222'], [-0.072, 0.045, 0.012, 0.012, '#c9a256']] as const) {
    box(tray, surface(colour, 0.4, 0.4), w, 0.004, d, x, 0.02, z);
  }
  box(tray, surface('#8c97a3', 0.25, 0.3), 0.075, 0.006, 0.155, 0.04, 0.011, 0.01, 0.004);
  part(tray, new T.CylinderGeometry(0.012, 0.012, 0.004, 16), surface('#111', 0.2), 0.02, 0.015, -0.05);
  box(tray, surface('#d34a2a', 0.6), 0.1, 0.012, 0.05, 0.11, 0.01, 0.07, 0.003);
  for (let i = 0; i < 6; i++) {
    const driver = part(tray, new T.CylinderGeometry(0.003, 0.003, 0.07, 8), surface('#c9cdd2', 0.25, 1), 0.075 + i * 0.012, 0.022, 0.07);
    driver.rotation.x = Math.PI / 2;
  }
  root.add(tray);

  // Repair tickets on a spike.
  part(root, new T.CylinderGeometry(0.03, 0.03, 0.01, 16), surface('#222', 0.5), 0.66, 0.005, -0.05);
  part(root, new T.CylinderGeometry(0.002, 0.002, 0.13, 6), surface('#ccc', 0.2, 1), 0.66, 0.07, -0.05);
  const rnd = seeded(23);
  for (let i = 0; i < 7; i++) {
    const ticket = box(root, surface(['#fbf6e7', '#fde7c8', '#e6f1f7'][i % 3], 0.85), 0.07, 0.001, 0.09, 0.66, 0.012 + i * 0.012, -0.05);
    ticket.rotation.set(rnd() * 0.15 - 0.07, rnd() * 3, rnd() * 0.15 - 0.07);
  }

  // The price board on the back wall.
  box(root, wood, 1.26, 0.86, 0.03, -0.6, 0.62, BACK + 0.03);
  panel(root, chalkboard(), 1.2, 0.8, -0.6, 0.62, BACK + 0.05, { roughness: 0.95 });

  // Open shelves of phone cases, chargers and cables on the left.
  const pine = new T.MeshPhysicalMaterial({ color: '#b88a5c', roughness: 0.6 });
  const tops = shelves(root, { x: -1.8, z: -1.5, wide: 1.2, high: 1.8, rows: 5, floor: FLOOR, wood: pine });
  const cases = ['#1f1f22', '#d6475c', '#3d7cc9', '#f2c94c', '#6fbf8e', '#e7e2da', '#8b5fbf'];
  row(root, tops[1], -1.5, -2.35, -1.25, cases, [0.08, 0.15, 0.02], 31);
  row(root, tops[2], -1.5, -2.35, -1.25, ['#f4f4f2', '#2d2d2d', '#f4f4f2'], [0.07, 0.09, 0.07], 37);
  row(root, tops[3], -1.5, -2.35, -1.25, cases.slice().reverse(), [0.08, 0.15, 0.02], 41);
  row(root, tops[0], -1.5, -2.35, -1.25, ['#c9b28a', '#a88f6a'], [0.22, 0.16, 0.25], 43);
  // A card on top of the shelves: what's for sale.
  const card = sign([{ text: 'For sale', size: 0.034, weight: 700, color: '#c4572f' },
    ...FOR_SALE.map(([what, price]) => ({ text: `${what}  ${price}`, size: 0.026, color: '#2a2420' }))], { width: 0.34, height: 0.24, background: '#fbf6e7', padding: 0.02, radius: 0.01 });
  panel(root, card, 0.34, 0.24, -1.8, tops[4] + 0.13, -1.38).rotation.x = -0.12;
  for (let i = 0; i < 6; i++) {                                         // (cables, coiled, on pegs at the top)
    const coil = part(root, new T.TorusGeometry(0.045, 0.006, 8, 24), surface(['#f4f4f2', '#222', '#3d7cc9'][i % 3], 0.5), -2.25 + i * 0.17, tops[4] - 0.12, -1.38);
    coil.rotation.y = 0.1;
  }

  plant(root, 2.3, -1.7, FLOOR, 1.5);

  // A shop bell over the door, and two warm pendants over the counter.
  part(root, new T.CylinderGeometry(0.015, 0.05, 0.08, 16), brass, 2.92, FLOOR + 2.25, 2.0);
  const lights = [pendant(root, -0.5, 0.9, -0.15, { power: 1.6, drop: 1.0 }), pendant(root, 0.5, 0.9, -0.15, { power: 1.6, drop: 1.0 })];

  merge(root, []);
  return {
    root,
    sky: '#efe6da',
    exposure: 1.0,
    environment: { url: '/mirror/rooms/repair-shop.hdr', intensity: 0.55, rotation: 0.8 },
    sun: { color: '#fff1dc', intensity: 20, position: [-4, 2.4, 0.6], target: [0.1, 0, -0.3], angle: 0.32, penumbra: 0.4, panes: true },
    quality(level) {
      for (const { light } of lights) light.visible = level !== 'low';
    },
    dispose() {
      release(root);
    },
  };
}
