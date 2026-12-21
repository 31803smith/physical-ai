// Match the viewer's built-in office when loading the night environment independently.
import * as T from 'three';
import type { RoomBuild, RoomContext } from './index';
import { box, footprint, part, release, surface } from './kit';

// All coordinates are metres relative to the work surface. Each asset has a
// centred origin at its bottom, independent of the artist's export transform.
function arrange(room: T.Group, display: T.Material) {
  function place(name: string, x: number, y: number, z: number, scale: number, turn = 0) {
    const prop = room.getObjectByName(name + '_prop')!;
    prop.position.set(x,y,z);
    prop.scale.setScalar(scale);
    prop.rotation.y = turn;
    return prop;
  }
  room.traverse(child => {
    if (!(child instanceof T.Mesh)) return;
    child.castShadow = child.receiveShadow = true;
    if (child.material.name === 'classic_laptop_screen') {
      // The original LCD is a solid colour. Map the desktop edge to edge.
      const position = child.geometry.getAttribute('position');
      const bounds = new T.Box3().setFromBufferAttribute(position);
      const uv = new T.BufferAttribute(new Float32Array(position.count * 2), 2);
      const point = new T.Vector3();
      for (let i=0; i<position.count; i++) {
        bounds.getParameter(point.fromBufferAttribute(position,i),point);
        uv.setXY(i,point.x,point.y);
      }
      child.geometry.setAttribute('uv',uv);
      child.material = display;
    }
  });
  const table = place('wooden_table_02', 0, 0, 0, 1);
  const size = new T.Box3().setFromObject(table).getSize(new T.Vector3());
  table.scale.set(1.56/size.x, .73/size.y, .76/size.z);
  table.position.y = -.73;
  const plant = place('potted_plant_04', -.68, 0, -.12, 1.12);
  footprint(plant, .14, .14, true);
  const laptop = place('classic_laptop', -.116, 0, -.185, .49, -.25);
  footprint(laptop, .65, .44, false);
  place('dining_chair_02', .28, -.73, .76, 1, 3.05);
  place('hanging_picture_frame_02', -.247, .335, -.377, .405);
  place('binder_notebook', .12, 0, .16, 1, -.2);
  place('book_encyclopedia_set_01', .35, 0, -.18, 1);
  const mug = place('mug', -.19, 0, .13, 1, -.2);
  const cup = new T.Group();
  cup.position.x = -.015;
  mug.add(cup);
  footprint(cup, .079, .079, true);
  part(cup, new T.CircleGeometry(.037,48), surface('#532912',.2), 0,.082,0).rotation.x = -Math.PI/2;
  part(cup, new T.RingGeometry(.034,.037,48), surface('#b27b47',.45), 0,.0822,0).rotation.x = -Math.PI/2;
}

function wallpaper() {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 320;
  const ctx = canvas.getContext('2d')!;
  const sky = ctx.createLinearGradient(0, 0, 0, canvas.height);
  sky.addColorStop(0, '#69b9c0');
  sky.addColorStop(0.83, '#ffca91');
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, 512, canvas.height);
  ctx.fillStyle = '#fff3cf';
  ctx.beginPath();
  ctx.arc(118, 116, 42, 0, 2 * Math.PI);
  ctx.fill();
  ['#7c969a', '#456974', '#1c394c'].forEach((colour, i) => {
    ctx.fillStyle = colour;
    ctx.beginPath();
    ctx.moveTo(0, 320);
    for (let x = 0; x <= 512; x++) {
      ctx.lineTo(x, 166 + 47 * i + Math.cos(x / 77 + i * 4) * 32 + Math.sin(x / 32) * 9);
    }
    ctx.lineTo(512, 320);
    ctx.fill();
  });
  const texture = new T.CanvasTexture(canvas);
  texture.colorSpace = T.SRGBColorSpace;
  return texture;
}

export async function build(ctx: RoomContext): Promise<RoomBuild> {
  const { scene: root } = await ctx.loader.loadAsync('/mirror/rooms/home-office-night.glb');
  arrange(root, new T.MeshPhysicalMaterial({
    color: '#141925', roughness: 0.2, emissive: 0xffffff,
    emissiveMap: wallpaper(), emissiveIntensity: ctx.hdr ? 3 : 1.3,
  }));
  const glow = new T.PointLight('#9ab8ff', 0.6, 1.4, 1.6);
  glow.position.set(-0.116, 0.16, -0.05);
  root.add(glow);
  box(root, surface('#5e4532'), 12, 0.04, 10, 0, -0.75, 0);
  box(root, surface('#4b5167'), 14, 6, 0.04, 0, 1, -0.41).castShadow = false;
  const trim = surface('#ede8de');
  const x = -1.21, w = 1.32;
  const sky = new T.MeshBasicMaterial({color: new T.Color(0.03, 0.05, 0.13)});
  part(root, new T.PlaneGeometry(w, 1.45), sky, x, 0.89, -0.38).castShadow = false;
  for (const dx of [-w/2, 0, w/2]) box(root, trim, 0.038, 1.48, 0.055, x+dx, 0.89, -0.36);
  for (const y of [0.16,0.65,1.14,1.61]) box(root, trim, w+0.05, 0.036, 0.07, x, y, -0.36);
  box(root, trim, w+0.1, 0.034, 0.135, x, 0.14, -0.32, 0.005);
  return {
    root, sky: '#070b16', exposure: 0.85,
    environment: { url: '/mirror/rooms/home-office-night.hdr', intensity: 0.03 },
    sun: {
      color: '#a2b7ef', intensity: ctx.hdr ? 3.2 : 0.99, position: [-2.6, 2.9, -2.6],
      target: [-0.85, 0, 0], angle: 0.2, penumbra: 0.35,
    },
    dispose: () => release(root),
  };
}
