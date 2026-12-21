// The DJ club: the robot is the DJ. It stands between two turntables and a mixer, in a booth in the middle of the crowd:
// dancers behind it up to a wall of light, and the floor in front, where its eye looks and people come with requests.
// Everything moves to the song that plays (music/now): the records turn, the meters jump, the beams sweep, the wall and
// the dancers keep the beat. With no music the room goes dim and they stand about. crowd/energy, 0 to 1, is how hard
// they dance, where the scene says it. Built in code but for the people (CC0, public/mirror/people).
// Metres, the booth's top at y = 0, the robot at (-0.42, 0, -0.1).
import * as T from 'three';
import world from '../physics.json';
import type { RoomBuild, RoomContext } from './index';
import { box, footprint, merge, panel, part, release, sign, surface } from './kit';
import { crowd, type Dancer } from './dj-club-crowd';

// The simulator reads this same file. Sizes are full XYZ metres and poses
// are body centres, with XYZW quaternions in the viewer's Y-up frame.
type Body = { id: string; size: number[]; position: number[]; quaternion?: number[] };
const bodies = new Map([...world.solids, ...world.loose].map(b => [b.id, b]));
function body(id: string): Body {
  const b = bodies.get(id);
  if (!b) throw new Error('Missing DJ body ' + id);
  return b;
}
function pose(object: T.Object3D, b: Body) {
  object.name = b.id;
  object.position.fromArray(b.position);
  if (b.quaternion) object.quaternion.fromArray(b.quaternion);
}
const floorBody = body('floor');
const FLOOR = floorBody.position[1] + floorBody.size[1] / 2;
const CEILING = body('ceiling').position[1] - body('ceiling').size[1] / 2;
const BACK = floorBody.position[2] - floorBody.size[2] / 2;
const FRONT = floorBody.position[2] + floorBody.size[2] / 2;
const SIDE = floorBody.size[0] / 2;
const { sin, cos, PI, min, floor: whole } = Math;
/** The light show's colours, a pair at a time, the next every 32 beats. */
const PAIRS = [['#ff2d8f', '#18c8ff'], ['#7c3cff', '#ff4f6a'], ['#12d6c0', '#8a4bff'], ['#ff7a2a', '#e02bd0']].map(pair => pair.map(one => new T.Color(one)));
const WHITE = new T.Color('#fff4e4');

const canvasOf = (w: number, h: number, draw: (c: CanvasRenderingContext2D) => void) => {
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  draw(canvas.getContext('2d')!);
  const map = new T.CanvasTexture(canvas);
  map.colorSpace = T.SRGBColorSpace;
  map.anisotropy = 8;
  return map;
};

/** A record: grooves in bands, as light catches them, round a printed label. */
const record = (label: string, ink: string, title: string, side: string) => canvasOf(1024, 1024, c => {
  c.fillStyle = '#0b0b0d';
  c.fillRect(0, 0, 1024, 1024);
  for (let r = 196; r < 505; r += 2.2) {
    const gap = [262, 318, 371, 436].some(one => Math.abs(one - r) < 3);
    c.strokeStyle = gap ? '#050506' : `rgb(${22 + 12 * sin(r * 1.7)},${22 + 12 * sin(r * 1.7)},${25 + 12 * sin(r * 1.7)})`;
    c.lineWidth = gap ? 4 : 1.1;
    c.beginPath(); c.arc(512, 512, r, 0, 2 * PI); c.stroke();
  }
  // (two soft wedges of light across the grooves, turning with it)
  for (const a of [0.5, 0.5 + PI]) {
    const wedge = c.createConicGradient(a, 512, 512);
    wedge.addColorStop(0, 'rgba(255,255,255,0)'); wedge.addColorStop(0.05, 'rgba(255,255,255,.14)'); wedge.addColorStop(0.1, 'rgba(255,255,255,0)'); wedge.addColorStop(1, 'rgba(255,255,255,0)');
    c.fillStyle = wedge;
    c.beginPath(); c.arc(512, 512, 505, 0, 2 * PI); c.arc(512, 512, 180, 0, 2 * PI, true); c.fill();
  }
  c.fillStyle = label;
  c.beginPath(); c.arc(512, 512, 172, 0, 2 * PI); c.fill();
  c.fillStyle = ink;
  c.textAlign = 'center';
  c.font = '800 46px Inter, "Helvetica Neue", Arial, sans-serif';
  c.fillText(title, 512, 440);
  c.font = '600 25px Inter, "Helvetica Neue", Arial, sans-serif';
  c.fillText(side, 512, 610);
  c.fillRect(392, 466, 240, 4);
  c.fillStyle = '#d8d8d8';
  c.beginPath(); c.arc(512, 512, 13, 0, 2 * PI); c.fill();
});

const PATTERN = /* glsl */`
  uniform float beats, energy, flash, quiet;
  uniform vec3 one, two;
  float hash(float n){ return fract(sin(n * 127.1) * 43758.5453); }
  float kick(){ float f = fract(beats); return exp(-4.5 * f); }
  // The wall's picture at a place (0 to 1 across and up): three, each for 16 beats: rings, bars, slanted waves.
  vec3 wall(vec2 p){
    float scene = mod(floor(beats / 16.), 3.);
    vec2 q = (p - vec2(.5, .42)) * vec2(2.6, 1.);
    float v;
    if (scene < .5) {
      float r = length(q);
      v = smoothstep(.16, 0., abs(fract(r * 1.5 - beats * .5) - .5) - .08) * (1.1 - .45 * r);
    } else if (scene < 1.5) {
      float column = floor(abs(p.x - .5) * 44.);
      float high = .16 + .74 * energy * (.35 + .65 * kick()) * (.35 + .65 * hash(column + floor(beats * 2.) * 7.));
      v = step(p.y, high) * (.45 + .55 * p.y / max(high, .05));
    } else {
      v = .5 + .5 * sin(q.x * 5. + q.y * 4. * sign(sin(floor(beats / 4.) * 3.14159 + .5)) - beats * 1.5708);
      v *= v * v;
    }
    vec3 c = mix(one, two, smoothstep(.15, .85, p.x + .25 * sin(beats * .2 + p.y * 3.)));
    float strength = mix(.5 + .5 * kick(), .35, quiet) * mix(.3 + .9 * energy, .13, quiet);
    return c * v * strength + vec3(1., .95, .88) * flash * (.35 + .65 * v);
  }`;

export async function build(ctx: RoomContext): Promise<RoomBuild> {
  const root = new T.Group();
  root.name = 'dj-club';
  if (new URLSearchParams(location.search).has('checkRoom')) {
    ctx.renderer.domElement.dataset.roomGeometry = JSON.stringify({
      frame: { units: 'm', up: '+Y', front: '+Z', origin: 'booth top at y=0', anchor: 'centre' },
      solids: [...world.solids, ...world.loose].map(b => ({
        ...b, part: b.id, turn: T.MathUtils.radToDeg(new T.Euler().setFromQuaternion(
          new T.Quaternion().fromArray(b.quaternion ?? [0, 0, 0, 1]), 'YXZ').y),
      })),
      missing: [], changes: [],
    });
  }
  const moving: T.Object3D[] = [];
  // Keep loose groups intact through the static merge. Both live playback
  // and replay replace their poses by name without any mesh-specific offsets.
  function loose(id: string, model: T.Group) {
    const b = body(id);
    const bounds = new T.Box3().setFromObject(model, true);
    const extent = bounds.getSize(new T.Vector3());
    if (bounds.isEmpty() || Math.min(extent.x, extent.y, extent.z) <= 0) throw new Error('Missing geometry for ' + id);
    const scale = new T.Vector3().fromArray(b.size).divide(extent);
    model.scale.copy(scale);
    model.position.copy(bounds.getCenter(new T.Vector3())).multiply(scale).negate();
    const pivot = new T.Group();
    pose(pivot, b);
    pivot.add(model);
    root.add(pivot);
    moving.push(pivot);
  }
  const glow = ctx.hdr ? 1 : 0.45;
  const uniforms = { beats: { value: 0 }, energy: { value: 0.6 }, flash: { value: 0 }, quiet: { value: 0 },
    one: { value: PAIRS[0][0].clone() }, two: { value: PAIRS[0][1].clone() }, gain: { value: glow } };

  // ---- The shell: poured floor, black ceiling, brick at the sides, the way out behind the dancers in front.
  const ground = new T.MeshPhysicalMaterial({ color: '#0d0c10', roughness: 0.34, metalness: 0.1, clearcoat: 0.6, clearcoatRoughness: 0.3 });
  box(root, ground, SIDE * 2, 0.04, FRONT - BACK, 0, FLOOR - 0.02, (FRONT + BACK) / 2).castShadow = false;
  const black = surface('#0c0b0f', 0.95);
  // (the ceiling, the sides and the wall behind the camera show only from inside: a camera that stands back further than
  // the club is high or deep looks in through them, not at their dark outside)
  const inside = (mat: T.Material, w: number, h: number, x: number, y: number, z: number) => {
    const one = part(root, new T.PlaneGeometry(w, h), mat, x, y, z);
    one.castShadow = false;
    return one.rotation;
  };
  inside(black, SIDE * 2, FRONT - BACK, 0, CEILING, (FRONT + BACK) / 2).x = PI / 2;
  const brick = canvasOf(512, 512, c => {
    c.fillStyle = '#1b1517'; c.fillRect(0, 0, 512, 512);
    for (let row = 0; row < 16; row++) for (let i = -1; i < 5; i++) {
      const tone = 34 + ((row * 31 + i * 57) % 23);
      c.fillStyle = `rgb(${tone + 14},${tone * 0.82},${tone * 0.86})`;
      c.fillRect(i * 112 + (row % 2) * 56 + 3, row * 32 + 3, 106, 26);
    }
  });
  brick.wrapS = brick.wrapT = T.RepeatWrapping;
  brick.repeat.set(7, 3.2);
  const walls = new T.MeshPhysicalMaterial({ map: brick, roughness: 0.9, bumpMap: brick, bumpScale: 1.2 });
  for (const s of [-1, 1]) inside(walls, FRONT - BACK, CEILING - FLOOR, s * SIDE, (CEILING + FLOOR) / 2, (FRONT + BACK) / 2).y = -s * PI / 2;
  inside(walls, SIDE * 2, CEILING - FLOOR, 0, (CEILING + FLOOR) / 2, FRONT).y = PI;
  box(root, black, SIDE * 2, CEILING - FLOOR, 0.06, 0, (CEILING + FLOOR) / 2, BACK - 0.03).castShadow = false;

  // ---- The wall of light behind the dancers: one panel of round lamps, and its shine on the floor.
  const wallW = 6.2, wallH = 2.75;
  const led = new T.Mesh(new T.PlaneGeometry(wallW, wallH), new T.ShaderMaterial({
    uniforms,
    vertexShader: 'varying vec2 at; void main(){ at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `varying vec2 at; uniform float gain; ${PATTERN}
      void main(){
        vec2 grid = vec2(124., 55.), cell = floor(at * grid) + .5;
        vec3 light = wall(cell / grid) * 1.15;
        float d = length(fract(at * grid) - .5), soft = fwidth(at.x * grid.x);
        float lamp = mix(smoothstep(.44, .3, d), .42, smoothstep(.35, .9, soft));
        gl_FragColor = vec4(vec3(.004, .004, .006) + light * lamp * gain, 1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  }));
  // Keep the diodes in front of the flush back wall even at low depth precision.
  led.position.set(0, FLOOR + 0.3 + wallH / 2, BACK + 0.012);
  root.add(led);
  box(root, surface('#08080a', 0.6, 0.4), wallW + 0.12, wallH + 0.12, 0.08, 0, FLOOR + 0.3 + wallH / 2, BACK - 0.06).castShadow = false;
  const shine = new T.Mesh(new T.PlaneGeometry(wallW + 1.4, 4.4), new T.ShaderMaterial({
    uniforms, transparent: true, depthWrite: false, blending: T.AdditiveBlending,
    vertexShader: 'varying vec2 at; void main(){ at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `varying vec2 at; uniform float gain; ${PATTERN}
      void main(){
        vec3 light = vec3(0.);
        for (int i = 0; i < 5; i++) light += wall(vec2(at.x + (float(i) - 2.) * .025, .12 + .16 * float(i)));
        // (never below 0: at the edge it falls a hair outside the plane, and pow of that is no number on some GPUs)
        float fade = pow(max(at.y, 0.), 2.2) * smoothstep(0., .18, at.x) * smoothstep(1., .82, at.x);
        gl_FragColor = vec4(light * .11 * fade * gain, 1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  }));
  shine.rotation.x = -PI / 2;
  shine.position.set(0, FLOOR + 0.004, BACK + 2.2);
  shine.raycast = () => undefined;
  root.add(shine);

  // ---- Two stacks of speakers at the wall's ends, and the steel over the floor with its lamps.
  const cabinet = surface('#121216', 0.62), cloth = surface('#1c1c21', 0.95), rubber = surface('#0a0a0b', 0.5), steel = surface('#51545c', 0.42, 0.85);
  const cones: T.Mesh[] = [];
  for (const s of [-1, 1]) {
    const stack = new T.Group();
    const speaker = body(s < 0 ? 'speaker-left' : 'speaker-right');
    pose(stack, speaker);
    stack.position.y -= speaker.size[1] / 2;
    for (let k = 0; k < 3; k++) {
      const y = (k + 0.5) * speaker.size[1] / 3;
      box(stack, cabinet, speaker.size[0], speaker.size[1] / 3, speaker.size[2] - 0.04, 0, y, 0, 0.015).castShadow = false;
      box(stack, cloth, 0.84, 0.62, 0.02, 0, y, 0.335).castShadow = false;
      for (const x of k < 2 ? [0] : [-0.2, 0.2]) {
        const r = k < 2 ? 0.27 : 0.15;
        part(stack, new T.TorusGeometry(r, 0.022, 10, 36), rubber, x, y, 0.35).castShadow = false;
        const cone = part(stack, new T.ConeGeometry(r * 0.94, 0.09, 36, 1, true), new T.MeshPhysicalMaterial({ color: '#26262c', roughness: 0.55, side: T.DoubleSide }), x, y, 0.33);
        cone.rotation.x = -PI / 2;
        cone.castShadow = false;
        cones.push(cone);
      }
    }
    root.add(stack);
    moving.push(...cones);
  }
  const truss = (z: number) => {
    for (const [y, dz] of [[2.28, -0.11], [2.28, 0.11], [2.1, 0]]) {
      const tube = part(root, new T.CylinderGeometry(0.02, 0.02, SIDE * 2 - 0.2, 8), steel, 0, y, z + dz);
      tube.rotation.z = PI / 2;
      tube.castShadow = false;
    }
    for (let i = 0; i < 26; i++) {
      const brace = part(root, new T.CylinderGeometry(0.008, 0.008, 0.26, 5), steel, -SIDE + 0.35 + i * 0.32, 2.19, z + (i % 2 ? 0.055 : -0.055));
      brace.rotation.set(i % 2 ? 0.5 : -0.5, 0, i % 4 < 2 ? 0.7 : -0.7);
      brace.castShadow = false;
    }
  };
  truss(-2.3);

  // ---- The moving lamps: each a small head under the steel, and its beam in the haze.
  const beamShape = new T.CylinderGeometry(0.035, 0.42, 4.4, 28, 1, true);
  beamShape.translate(0, -2.2, 0);
  const heads = [-3.1, -1.9, -0.7, 0.6, 1.8, 3].map((x, i) => {
    const head = new T.Group();
    head.position.set(x, 2.04, -2.3);
    part(head, new T.CylinderGeometry(0.055, 0.07, 0.17, 18), rubber, 0, 0.02, 0).castShadow = false;
    const lens = part(head, new T.SphereGeometry(0.05, 14, 10), new T.MeshBasicMaterial({ color: '#fff' }), 0, -0.07, 0);
    lens.castShadow = false;
    const own = { colour: { value: new T.Color() }, power: { value: 0 } };
    const beam = new T.Mesh(beamShape, new T.ShaderMaterial({
      uniforms: own, transparent: true, depthWrite: false, blending: T.AdditiveBlending, side: T.DoubleSide,
      vertexShader: `varying float down; varying vec3 n, v;
        void main(){ down = -position.y / 4.4; vec4 p = modelViewMatrix * vec4(position, 1.); n = normalMatrix * normal; v = -p.xyz; gl_Position = projectionMatrix * p; }`,
      fragmentShader: `uniform vec3 colour; uniform float power; varying float down; varying vec3 n, v;
        void main(){
          float across = pow(abs(dot(normalize(n), normalize(v))), 2.4);
          float along = pow(1. - clamp(down, 0., 1.), 1.7) * smoothstep(0., .02, down);
          gl_FragColor = vec4(colour * power * across * along, 1.);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }));
    beam.position.y = -0.07;
    beam.renderOrder = 3;
    beam.raycast = () => undefined;
    beam.frustumCulled = false;
    head.add(beam);
    root.add(head);
    moving.push(head);
    return { head, lens: lens.material as T.MeshBasicMaterial, own, x, side: i % 2, i };
  });

  // ---- The bar at the right: a lit shelf of bottles over a dark counter. A banquette and a neon line at the left.
  const bar = new T.Group();
  bar.position.set(SIDE - 0.05, FLOOR, 0.1);
  bar.rotation.y = -PI / 2;
  box(bar, surface('#1d1416', 0.5), 3.2, 1.05, 0.5, 0, 0.525, 0.95, 0.01).castShadow = false;
  box(bar, new T.MeshPhysicalMaterial({ color: '#2a1a14', roughness: 0.2, clearcoat: 1 }), 3.3, 0.045, 0.6, 0, 1.07, 0.95, 0.008).castShadow = false;
  const amber = new T.MeshBasicMaterial({ color: new T.Color('#ff9a3c').multiplyScalar(1.5 * glow) });
  for (const y of [1.2, 1.62, 2.04]) {
    box(bar, surface('#15100f', 0.5), 3, 0.025, 0.24, 0, y, 0.16).castShadow = false;
    box(bar, amber, 2.96, 0.012, 0.012, 0, y - 0.02, 0.05).castShadow = false;
  }
  const bottle = new T.LatheGeometry([[0, 0], [0.036, 0], [0.038, 0.01], [0.038, 0.17], [0.03, 0.2], [0.013, 0.225], [0.012, 0.29], [0.015, 0.292], [0.015, 0.305], [0, 0.306]].map(([x, y]) => new T.Vector2(x, y)), 14);
  const bottles = new T.InstancedMesh(bottle, new T.MeshPhysicalMaterial({ roughness: 0.12, clearcoat: 1, emissive: '#5a2c10', emissiveIntensity: 0.5 }), 66);
  const m = new T.Matrix4(), q = new T.Quaternion(), tint = new T.Color();
  for (let i = 0; i < 66; i++) {
    const shelf = whole(i / 22), k = i % 22, high = 0.85 + 0.25 * ((i * 0.618) % 1);
    bottles.setMatrixAt(i, m.compose(new T.Vector3(-1.4 + k * 0.133 + 0.02 * sin(i * 3), 1.213 + shelf * 0.42, 0.16 + 0.03 * cos(i * 5)), q, new T.Vector3(1, high, 1)));
    bottles.setColorAt(i, tint.set(['#7a3d14', '#1d4a34', '#c98d3a', '#e8d9bf', '#5a1620', '#2b5f78'][(i * 7) % 6]));
  }
  bottles.castShadow = false;
  bar.add(bottles);
  const barLight = new T.PointLight('#ff9d4a', 2.6 * glow, 3.2, 2);
  barLight.position.set(0, 1.7, 0.75);
  bar.add(barLight);
  root.add(bar);
  const leather = surface('#3a1220', 0.42);
  for (const z of [-2.6, -0.6, 1.4]) {
    box(root, leather, 0.55, 0.42, 1.9, -SIDE + 0.33, FLOOR + 0.21, z, 0.05).castShadow = false;
    box(root, leather, 0.16, 0.55, 1.9, -SIDE + 0.13, FLOOR + 0.62, z, 0.05).castShadow = false;
  }
  const tube = new T.MeshBasicMaterial({ color: '#ffffff' });
  for (const y of [0.75, 0.92]) {
    const neon = part(root, new T.CylinderGeometry(0.013, 0.013, 6.4, 8), tube, -SIDE + 0.06, y, -0.6);
    neon.rotation.x = PI / 2;
    neon.castShadow = false;
  }
  // (the wall the lamp's eye sees, past the people in front of it: the way out, and the club's name)
  panel(root, sign([{ text: 'EXIT', size: 0.15, weight: 800, color: '#eafff1' }], { width: 0.5, height: 0.2, background: '#0b8f45', padding: 0.022, align: 'center', radius: 0.02 }),
    0.5, 0.2, 2.6, FLOOR + 2.35, FRONT - 0.05, { glow: 1.2 * glow }).rotation.y = PI;
  box(root, surface('#111014', 0.6), 1, 2.1, 0.05, 2.6, FLOOR + 1.05, FRONT - 0.05).castShadow = false;
  const name = sign([{ text: 'FILAMENT', size: 0.34, weight: 800, color: '#ffd2a0', font: 'Inter, "Helvetica Neue", Arial, sans-serif' }], { width: 2.2, height: 0.5, padding: 0.07, align: 'center' });
  panel(root, name, 2.2, 0.5, -0.8, 0.95, FRONT - 0.05, { glow: 2 * glow, transparent: true }).rotation.y = PI;

  // ---- The booth: a black top with a lit edge, the club's name on its front.
  const top = new T.MeshPhysicalMaterial({ color: '#08080a', roughness: 0.42, clearcoat: 0.35, clearcoatRoughness: 0.35 });
  const booth = body('booth'), boothX = booth.position[0], boothW = booth.size[0];
  const pedestal = body('pedestal');
  box(root, top, boothW, booth.size[1], booth.size[2], ...booth.position as [number, number, number], 0.008);
  box(root, surface('#17151b', 0.7), ...pedestal.size as [number, number, number], ...pedestal.position as [number, number, number]).castShadow = false;
  const edge = new T.MeshBasicMaterial({ color: '#ffffff' });
  for (const z of [0.342, -0.462]) box(root, edge, boothW - 0.04, 0.008, 0.006, boothX, -0.046, z).castShadow = false;
  const plate = sign([{ text: 'FILAMENT', size: 0.2, weight: 800, color: '#ffffff', font: 'Inter, "Helvetica Neue", Arial, sans-serif' }], { width: 1.5, height: 0.3, padding: 0.05, align: 'center' });
  const front = panel(root, plate, 1.5, 0.3, boothX, -0.42, 0.275, { glow: 1.6 * glow, transparent: true });
  footprint(root, boothW, 0.9, false, 0.5).position.set(boothX, FLOOR + 0.002, -0.07);

  // The split steel rail leaves a metre-wide request gap at the front.
  const gunmetal = surface('#403c47', 0.28, 0.86);
  for (const b of world.solids) {
    if (!b.id.startsWith('rail-') && !b.id.startsWith('post-')) continue;
    const radius = b.size[0] / 2;
    const tube = part(root, new T.CylinderGeometry(radius, radius, b.size[1], 24), gunmetal, 0, 0, 0);
    pose(tube, b);
    if (b.id.startsWith('rail-')) {
      for (const side of [-1, 1]) {
        const collar = part(tube, new T.CylinderGeometry(radius + 0.001, radius + 0.001, 0.012, 24),
          steel, 0, side * (b.size[1] / 2 - 0.014), 0);
        collar.castShadow = false;
      }
    }
  }

  // ---- Two turntables.
  const aluminium = new T.MeshPhysicalMaterial({ color: '#2d2e33', roughness: 0.38, metalness: 0.75 });
  const chrome = surface('#c9ccd2', 0.18, 1), dark = surface('#141417', 0.5), knobs = surface('#0e0e10', 0.42);
  const platters: T.Group[] = [];
  const lampOn = (colour: string, power = 3) => new T.MeshBasicMaterial({ color: new T.Color(colour).multiplyScalar(power * glow) });
  const deck = (side: string, label: [string, string, string, string]) => {
    const g = new T.Group();
    const base = body('deck-' + side);
    pose(g, base);
    g.position.y -= base.size[1] / 2;
    const turn = g.rotation.y;
    const lift = base.size[1] - 0.09;
    box(g, aluminium, base.size[0], base.size[1] - 0.015, base.size[2], 0, (base.size[1] + 0.015) / 2, 0, 0.012);
    for (const [fx, fz] of [[-0.18, -0.13], [0.18, -0.13], [-0.18, 0.13], [0.18, 0.13]]) part(g, new T.CylinderGeometry(0.025, 0.028, 0.02, 20), rubber, fx, 0.01, fz);
    const raised = g.children.length;
    const platter = new T.Group();
    platter.position.set(-0.052, 0.09, 0);
    part(platter, new T.CylinderGeometry(0.163, 0.166, 0.018, 72), chrome, 0, 0.004, 0);
    // (the dots round a platter's rim)
    const dots = new T.InstancedMesh(new T.BoxGeometry(0.003, 0.004, 0.003), dark, 90);
    for (let i = 0; i < 90; i++) dots.setMatrixAt(i, m.compose(new T.Vector3(0.1652 * cos(i * 2 * PI / 90), 0.005, 0.1652 * sin(i * 2 * PI / 90)), q.identity(), new T.Vector3(1, 1, 1)));
    platter.add(dots);
    const vinyl = new T.MeshPhysicalMaterial({ map: record(...label), roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.12 });
    const disc = part(platter, new T.CircleGeometry(0.151, 72), vinyl, 0, 0.0155, 0);
    disc.rotation.x = -PI / 2;
    part(platter, new T.CylinderGeometry(0.0035, 0.0035, 0.018, 10), chrome, 0, 0.02, 0);
    g.add(platter);
    platters.push(platter);
    moving.push(platter);
    // The arm: its base and weight at the back right, a bent tube to the needle on the record.
    part(g, new T.CylinderGeometry(0.034, 0.038, 0.016, 32), aluminium, 0.165, 0.098, -0.105);
    part(g, new T.CylinderGeometry(0.014, 0.016, 0.034, 20), chrome, 0.165, 0.118, -0.105);
    const bend = new T.CatmullRomCurve3([[0.172, 0.132, -0.142], [0.165, 0.132, -0.105], [0.15, 0.13, -0.02], [0.125, 0.126, 0.055], [0.068, 0.117, 0.098]].map(([a, b, c]) => new T.Vector3(a, b, c)));
    part(g, new T.TubeGeometry(bend, 32, 0.0042, 8), chrome, 0, 0, 0);
    const weight = part(g, new T.CylinderGeometry(0.0145, 0.0145, 0.032, 20), dark, 0.1745, 0.132, -0.155);
    weight.rotation.x = PI / 2;
    const shell = box(g, dark, 0.018, 0.01, 0.04, 0.058, 0.1135, 0.107, 0.002);
    shell.rotation.y = -0.95;
    // Start, its two speeds, the pitch slider and the little lamp that lights the needle.
    box(g, chrome, 0.034, 0.008, 0.034, -0.196, 0.094, 0.148, 0.002);
    for (const bx of [-0.16, -0.138]) box(g, dark, 0.016, 0.006, 0.01, bx, 0.093, 0.158, 0.001);
    box(g, dark, 0.026, 0.004, 0.13, 0.192, 0.0915, 0.078, 0.001);
    box(g, chrome, 0.022, 0.012, 0.012, 0.192, 0.097, 0.072 + 0.02 * turn, 0.002);
    part(g, new T.CylinderGeometry(0.0022, 0.0022, 0.002, 8), lampOn('#4dff8a'), 0.192, 0.0945, 0.15);
    part(g, new T.CylinderGeometry(0.008, 0.009, 0.026, 14), chrome, 0.12, 0.102, 0.148);
    part(g, new T.SphereGeometry(0.0045, 10, 8), lampOn('#ff5a3a', 4), -0.19, 0.104, 0.118).castShadow = false;
    for (const detail of g.children.slice(raised)) detail.position.y += lift;
    footprint(g, base.size[0], base.size[2]);
    root.add(g);
  };
  deck('left', ['#f0563d', '#fff3e2', 'Slow Burn', 'A · 33 RPM']);
  deck('right', ['#f4c542', '#231a08', 'Night Shift', 'B · 33 RPM']);

  // ---- The mixer, at the lamp's right hand: four channels of knobs and faders, and meters that jump with the beat.
  const mixer = new T.Group();
  const consoleBody = body('mixer');
  pose(mixer, consoleBody);
  mixer.position.y -= consoleBody.size[1] / 2;
  mixer.scale.set(consoleBody.size[0] / 0.32, consoleBody.size[1] / 0.1085, consoleBody.size[2] / 0.36);
  box(mixer, aluminium, 0.32, 0.085, 0.36, 0, 0.0475, 0, 0.01);
  const face = 0.0915;
  const pots = new T.InstancedMesh(new T.CylinderGeometry(0.0082, 0.0095, 0.016, 16), knobs, 24);
  const marks = new T.InstancedMesh(new T.BoxGeometry(0.0016, 0.002, 0.008), lampOn('#ffffff', 0.9), 24);
  const channel = (k: number) => -0.117 + k * 0.062 + (k > 1 ? 0.048 : 0);
  for (let i = 0; i < 24; i++) {
    const k = i % 4, row = whole(i / 4), a = -1.2 + 2.4 * ((i * 0.618) % 1);
    const px = channel(k), pz = -0.152 + row * 0.029;
    pots.setMatrixAt(i, m.compose(new T.Vector3(px, face + 0.008, pz), q.identity(), new T.Vector3(1, 1, 1)));
    marks.setMatrixAt(i, m.compose(new T.Vector3(px + 0.004 * sin(a), face + 0.0165, pz - 0.004 * cos(a)), q.setFromAxisAngle(T.Object3D.DEFAULT_UP, -a), new T.Vector3(1, 1, 1)));
  }
  q.identity();
  mixer.add(pots, marks);
  for (let k = 0; k < 4; k++) {
    box(mixer, dark, 0.006, 0.002, 0.085, channel(k), face, 0.076).castShadow = false;
    box(mixer, chrome, 0.02, 0.013, 0.011, channel(k), face + 0.006, 0.05 + [0.008, 0.044, 0.02, 0.056][k], 0.002);
    part(mixer, new T.CylinderGeometry(0.0062, 0.0062, 0.005, 14), lampOn(k === 1 || k === 2 ? '#ff8a2a' : '#5a3a20', k === 1 || k === 2 ? 2.6 : 0.5), channel(k), face + 0.002, 0.13);
  }
  box(mixer, dark, 0.11, 0.002, 0.006, 0, face, 0.158).castShadow = false;
  box(mixer, chrome, 0.012, 0.013, 0.022, 0.018, face + 0.006, 0.158, 0.002);
  const METERS = 2, STEPS = 14;
  const meters = new T.InstancedMesh(new T.BoxGeometry(0.0095, 0.002, 0.0062), new T.MeshBasicMaterial(), METERS * STEPS);
  for (let i = 0; i < METERS * STEPS; i++) {
    meters.setMatrixAt(i, m.compose(new T.Vector3(i % 2 ? 0.0085 : -0.0085, face + 0.001, 0.108 - whole(i / 2) * 0.0092), q, new T.Vector3(1, 1, 1)));
    meters.setColorAt(i, tint.set('#1c2a20'));
  }
  meters.castShadow = false;
  mixer.add(meters);
  footprint(mixer, 0.32, 0.36);
  root.add(mixer);

  // ---- What a DJ leaves about: headphones, water, a drink, a cleaning brush and a crate of records.
  const phones = new T.Group();

  const band = part(phones, new T.TorusGeometry(0.078, 0.0075, 12, 40, PI * 1.1), dark, 0, 0, 0);
  band.rotation.set(-PI / 2, 0, -0.16);
  for (const s of [-1, 1]) {
    const cup = part(phones, new T.CylinderGeometry(0.036, 0.034, 0.024, 28), dark, s * 0.079, 0, 0.026);
    cup.rotation.z = PI / 2 + s * 0.12;
    const pad = part(phones, new T.TorusGeometry(0.027, 0.01, 12, 28), surface('#222226', 0.85), s * 0.064, 0, 0.026);
    pad.rotation.y = PI / 2;
    const ring = part(phones, new T.TorusGeometry(0.023, 0.0016, 8, 28), lampOn('#ff8a2a', 1.4), s * 0.0925, 0, 0.026);
    ring.rotation.y = PI / 2;
  }
  loose('headphones', phones);
  // A wireless pair can move without leaving a cable hanging in mid-air.
  const water = new T.Group();
  part(water, new T.CylinderGeometry(0.031, 0.031, 0.17, 24), new T.MeshPhysicalMaterial({ color: '#bfe3ee', roughness: 0.08, transparent: true, opacity: 0.42, clearcoat: 1 }), 0, 0.085, 0);
  part(water, new T.CylinderGeometry(0.0315, 0.0315, 0.05, 24, 1, true), surface('#f3efe6', 0.6), 0, 0.09, 0);
  part(water, new T.CylinderGeometry(0.014, 0.014, 0.02, 18), surface('#2f6fd0', 0.4), 0, 0.195, 0);
  part(water, new T.CylinderGeometry(0.013, 0.03, 0.016, 24), new T.MeshPhysicalMaterial({ color: '#bfe3ee', roughness: 0.08, transparent: true, opacity: 0.42 }), 0, 0.178, 0);
  loose('water', water);

  // Rolled rim, a dark drink, foil bands and a printed sound wave.
  const drink = new T.Group();
  const enamel = canvasOf(512, 256, c => {
    c.fillStyle = '#073541'; c.fillRect(0, 0, 512, 256);
    c.fillStyle = '#46e2c5';
    for (let i = 0; i < 64; i++) {
      const h = 7 + Math.abs(sin(i * 0.42) * cos(i * 0.29)) * 54;
      c.fillRect(i * 8, 162 - h / 2, 5, h);
    }
    c.fillStyle = '#fff6cb'; c.font = '900 31px sans-serif'; c.textAlign = 'center';
    for (const x of [0, 256, 512]) c.fillText('FILAMENT', x, 98);
    for (const y of [18, 224, 234]) c.fillRect(0, y, 512, 4);
  });
  part(drink, new T.CylinderGeometry(0.039, 0.029, 0.113, 48, 1, true),
    new T.MeshStandardMaterial({map: enamel, side: T.DoubleSide, roughness: 0.34}), 0, 0.0565, 0);
  part(drink, new T.TorusGeometry(0.039, 0.002, 10, 48), surface('#f6dfae'), 0, 0.113, 0).rotation.x = PI / 2;
  part(drink, new T.CylinderGeometry(0.038, 0.038, 0.002, 48), surface('#361c10', 0.11), 0, 0.097, 0);
  part(drink, new T.CircleGeometry(0.029, 48), dark, 0, 0, 0).rotation.x = PI / 2;
  loose('cup', drink);

  // The small carbon-fibre record brush lies on its bristles.
  const brush = new T.Group();
  box(brush, dark, 0.136, 0.014, 0.024, 0, 0.007, 0);
  box(brush, aluminium, 0.145, 0.021, 0.032, 0, 0.0245, 0, 0.004);
  box(brush, surface('#e2a44c', 0.28, 0.58), 0.13, 0.002, 0.002, 0, 0.027, 0.016);
  for (const x of [-0.058, 0.058]) {
    for (let i = -2; i <= 2; i++) box(brush, rubber, 0.0018, 0.001, 0.021, x + i * 0.004, 0.035, 0);
  }
  panel(brush, sign([{text: 'ANTI-STATIC', size: 0.009, weight: 700, color: '#eee5d2'}],
    {width: 0.078, height: 0.016, align: 'center', padding: 0.002, background: '#242429'}),
    0.078, 0.016, 0, 0.0352, 0).rotation.x = -PI / 2;
  loose('brush', brush);
  const crate = new T.Group();
  pose(crate, body('crate'));
  crate.position.y -= body('crate').size[1] / 2;
  const plastic = surface('#26262c', 0.6);
  box(crate, plastic, 0.34, 0.012, 0.3, 0, 0.006, 0);
  for (const [x, z, w, d] of [[-0.165, 0, 0.012, 0.3], [0.165, 0, 0.012, 0.3], [0, -0.145, 0.34, 0.012], [0, 0.145, 0.34, 0.012]]) box(crate, plastic, w, 0.17, d, x, 0.085, z);
  const inks = [['#f0563d', '#ffe9d6'], ['#1b1b3a', '#ff6f91'], ['#e7e3d4', '#d1495b'], ['#00798c', '#edae49'], ['#2e294e', '#f4d35e'], ['#151515', '#18c8ff'], ['#f4c542', '#231a08']];
  inks.forEach(([paper, ink], i) => {
    const art = canvasOf(192, 192, c => {
      c.fillStyle = paper; c.fillRect(0, 0, 192, 192);
      c.fillStyle = ink;
      if (i % 3 === 0) for (let k = 0; k < 6; k++) c.fillRect(16 + k * 28, 30 + ((k * 37 + i * 19) % 60), 16, 120);
      else if (i % 3 === 1) { c.beginPath(); c.arc(96, 96, 62, 0, 2 * PI); c.fill(); c.fillStyle = paper; c.beginPath(); c.arc(96, 96, 22 + i * 3, 0, 2 * PI); c.fill(); }
      else for (let k = 0; k < 7; k++) { c.beginPath(); c.arc(96, 190, 24 + k * 24, PI, 2 * PI); c.lineWidth = 9; c.strokeStyle = ink; c.stroke(); }
    });
    const sleeve = box(crate, new T.MeshPhysicalMaterial({ map: art, roughness: 0.55 }), 0.305, 0.305, 0.005, 0, 0.162, -0.11 + i * 0.034);
    sleeve.rotation.x = -0.12 - 0.05 * (i % 3);
  });
  footprint(crate, 0.36, 0.32);
  root.add(crate);

  // ---- The mirror ball, high behind the booth.
  const ball = new T.Mesh(new T.IcosahedronGeometry(0.2, 5), new T.MeshPhysicalMaterial({ color: '#e8edf4', metalness: 1, roughness: 0.12, flatShading: true }));
  ball.position.set(0.75, 1.62, -1.7);
  root.add(ball);
  moving.push(ball);
  part(root, new T.CylinderGeometry(0.004, 0.004, CEILING - 1.82, 6), steel, 0.75, (CEILING + 1.82) / 2, -1.7).castShadow = false;

  // ---- The light that really falls: two colours from the steel onto the dancers and the booth, the wall's glow behind.
  const washes = [-1, 1].map(s => {
    const wash = new T.SpotLight('#ffffff', 0, 9, 0.62, 0.8, 1.1);
    wash.position.set(s * 2.4, 2.1, -0.4);
    wash.target.position.set(s * 0.6, FLOOR + 0.6, -2);
    root.add(wash, wash.target);
    return wash;
  });
  const back = new T.PointLight('#ffffff', 0, 7, 1.4);
  back.position.set(0, 1.1, BACK + 0.9);
  // (over the booth, out onto the floor: the faces the robot's eye must read)
  const ahead = new T.SpotLight('#ffffff', 0, 7, 0.85, 0.9, 1.1);
  ahead.position.set(-0.3, 2.1, -0.5);
  ahead.target.position.set(-0.3, -0.5, 1.7);
  root.add(back, ahead, ahead.target, new T.HemisphereLight('#3d3a66', '#150f1c', 0.35));

  // ---- The people. Behind the booth they face it; in front they stand wide, so nobody hides the lamp.
  const face2 = (x: number, z: number) => Math.atan2(-0.2 - x, -0.1 - z);
  const people: [number, number, string, string, string, string, number?][] = [
    [-1.12, -1.75, 'punk-woman', '#e0457b', '#e9b48c', '#6a2fb5', 0.98], [0.42, -1.9, 'hoodie', '#f2b632', '#8a5636', '#17110e'], [1.35, -1.75, 'casual-woman', '#e9e4da', '#c98a62', '#2a1710', 0.97],
    [-0.32, -2.35, 'casual-man', '#2f9aa8', '#5f3a25', '#120d0b'], [-1.95, -2.35, 'business-man', '#5b4a86', '#efc4a2', '#4a2a16'], [2.05, -2.45, 'punk-man', '#b23a2e', '#d9a37c', '#1fb59a'],
    [0.98, -2.75, 'dress-woman', '#d8344f', '#6d432b', '#1a1210', 0.98], [-1.2, -2.95, 'beach', '#f07f3c', '#b87a52', '#e0b45c'],
    [2.75, -3.1, 'hoodie', '#3fa36b', '#f0c9aa', '#a4532a'], [0.25, -3.35, 'punk-woman', '#8f6bff', '#7a4b30', '#e8e0d0'], [-2.65, -3.3, 'casual-woman', '#f4a7c0', '#f0c9aa', '#7c3a1c'],
    [1.65, -3.65, 'casual-man', '#d9d2c4', '#c98a62', '#1c1512'], [-0.7, -3.85, 'dress-woman', '#2fb5c9', '#e9b48c', '#b5482a'],
    [2.5, 2.9, 'beach', '#e7c34a', '#5f3a25', '#120d0b'], [-2.4, 2.7, 'punk-man', '#3c62b8', '#efc4a2', '#d8344f'], [-3.0, 1.2, 'casual-woman', '#c7553d', '#8a5636', '#17110e'],
    [2.9, 1.35, 'hoodie', '#9a4bd0', '#d9a37c', '#2a1710'], [0.9, 3.9, 'business-man', '#37445c', '#6d432b', '#120d0b'],
  ];
  const dancers: Dancer[] = people.map(([x, z, who, shirt, skin, hair, tall], i) => ({ at: [x, z], who, top: shirt, skin, hair, tall, facing: face2(x, z) + 0.35 * sin(i * 2.7) }));
  const floorful = await crowd(dancers, FLOOR);
  root.add(floorful.root);
  moving.push(floorful.root, led, shine);
  merge(root, moving);

  // ---- The music. Before the room hears of any, a set is on, so the club is never seen dead; from the first music/now it
  // follows the song: its beat, its drops, and quiet when nothing plays.
  let position: (() => number) | undefined;
  let bpm = 122, playing = true, heard = false, at = 0, told: number | null = null, drops: number[] = [], seconds = 0;
  let energy = 0.62, quiet = 0, flash = 0, level = 1, count = people.length, last = -1;
  const one = new T.Color(), two = new T.Color();
  const dress = (t: number, dt: number) => {
    const previous = seconds;
    if (playing) seconds = position ? position() : seconds + dt;
    at = seconds * bpm / 60;
    const crossed = drops.some(drop => seconds >= drop && previous < drop);
    if (crossed) flash = 1;
    const since = min(...drops.map(drop => seconds >= drop ? seconds - drop : Infinity), Infinity);
    const before = min(...drops.map(drop => drop > seconds ? drop - seconds : Infinity), Infinity);
    // (a drop: the room holds its breath for four beats, then lets go for thirty-two)
    const song = !playing ? 0.04 : before < 240 / bpm ? 0.3 : since < 1920 / bpm ? 1 : T.MathUtils.clamp(0.42 + (bpm - 100) / 90, 0.2, 0.78);
    const want = (told ?? song) * (playing ? level : 0.25);
    const ease = dt ? 1 - Math.exp(-1.6 * dt) : 1;
    energy += (want - energy) * ease;
    quiet += (+!playing - quiet) * ease;
    flash *= Math.exp(-3.2 * dt);
    const pair = PAIRS[whole(at / 32) % PAIRS.length], soon = PAIRS[(whole(at / 32) + 1) % PAIRS.length], over = T.MathUtils.smoothstep(at % 32, 30, 32);
    one.copy(pair[0]).lerp(soon[0], over);
    two.copy(pair[1]).lerp(soon[1], over);
    const kick = playing ? Math.exp(-4.5 * (at % 1)) : 0, lit = (1 - quiet) * (0.35 + 0.65 * energy);
    uniforms.beats.value = playing ? at : at + 0.1 * t;
    uniforms.energy.value = energy;
    uniforms.flash.value = flash;
    uniforms.quiet.value = quiet;
    uniforms.one.value.copy(one);
    uniforms.two.value.copy(two);
    heads.forEach(({ head, lens, own, x, side, i }) => {
      const way = whole(at / 16) % 2, p = at / (energy > 0.7 ? 4 : 8) * 2 * PI;
      const swing = way ? sin(p + i * 0.9) : sin(p) * (x < 0 ? -1 : 1);
      head.rotation.set(0.32 + 0.3 * cos(p * 0.5 + i), 0, -0.12 * x + 0.55 * swing * (0.5 + 0.5 * energy));
      const on = whole(at) % 2 === side || energy < 0.7 ? 1 : 0.25;
      own.colour.value.copy(side ? two : one).lerp(WHITE, flash);
      own.power.value = glow * (0.34 * lit * on * (0.6 + 0.4 * kick) + 0.6 * flash);
      lens.color.copy(own.colour.value).multiplyScalar(glow * (0.2 + 5 * lit * on + 8 * flash));
    });
    washes.forEach((wash, i) => {
      wash.color.copy(i ? two : one).lerp(WHITE, flash * 0.7);
      wash.intensity = glow * (5 + 26 * lit * (0.65 + 0.35 * kick) + 30 * flash);
      wash.target.position.x = (i ? 1 : -1) * 0.7 + 0.9 * sin(at * PI / 8 + i * 2);
    });
    back.color.copy(one).lerp(two, 0.5 + 0.5 * sin(at * PI / 16));
    back.intensity = glow * (1.2 + 9 * lit * (0.5 + 0.5 * kick) + 14 * flash);
    ahead.color.copy(two).lerp(one, 0.5 + 0.5 * sin(at * PI / 16)).lerp(WHITE, 0.6);
    ahead.intensity = glow * (9 + 7 * lit);
    floorful.rim(one, two, glow * (0.25 + 1.15 * lit * (0.6 + 0.4 * kick) + 1.4 * flash));
    edge.color.copy(one).lerp(two, 0.5 + 0.5 * sin(at * PI / 4)).multiplyScalar(glow * (0.7 + 2.2 * lit * (0.6 + 0.4 * kick)));
    tube.color.copy(one).multiplyScalar(glow * (0.9 + 1.6 * lit));
    (front.material as T.MeshPhysicalMaterial).emissiveIntensity = glow * (0.5 + 1.3 * lit);
    for (const platter of platters) if (playing) platter.rotation.y -= dt * 2 * PI * 33.3 / 60;
    for (const cone of cones) cone.position.z = 0.33 + 0.014 * kick * energy;
    ball.rotation.y = 0.25 * t;
    // (the meters: a step lower each sixth of a beat, each side a little different)
    const tick = playing ? whole(at * 6) : -2;
    if (tick !== last) {
      last = tick;
      for (let i = 0; i < METERS * STEPS; i++) {
        const high = playing ? STEPS * (0.28 + 0.5 * energy * kick + 0.2 * Math.abs(sin(at * 2.3 + (i % 2) * 1.1))) : 0, step = whole(i / 2);
        const colour = step > 11 ? '#ff3b30' : step > 8 ? '#ffc02e' : '#36f07c';
        meters.setColorAt(i, tint.set(colour).multiplyScalar(step < high ? 2.4 * glow : 0.07));
      }
      meters.instanceColor!.needsUpdate = true;
    }
    floorful.update(at, energy, dt);
  };
  dress(0, 0);

  return {
    root,
    sky: '#050407',
    exposure: 1,
    view: { back: 1.6, up: 0.18, see: [0, -2.2] },
    environment: { url: '/mirror/rooms/dj-club.hdr', intensity: 0.2 },
    // A warm pin spot on the booth, as clubs have: the one light that is white, so the lamp and the decks read true.
    sun: { color: '#ffdcb4', intensity: 6.5, position: [0.35, 2.3, 1.7], target: [-0.25, 0, -0.1], angle: 0.36, penumbra: 0.85 },
    topics: ['music/now', 'music/volume', 'crowd/energy'],
    onTopic(topic, message) {
      const said = (message ?? {}) as { position?: () => number; state?: string; bpm?: number; position_s?: number; drops_at_s?: number[]; level?: number | string };
      if (topic === 'crowd/energy') { if (typeof said.level === 'number') told = T.MathUtils.clamp(said.level, 0, 1); return; }
      if (topic === 'music/volume') { level = said.level === 'low' ? 0.4 : 1; return; }
      position = typeof said.position === 'function' ? said.position : undefined;
      playing = said.state === 'playing';
      if (playing) {
        if (typeof said.bpm === 'number' && said.bpm > 30 && said.bpm < 260) bpm = said.bpm;
        seconds = typeof said.position_s === 'number' ? said.position_s : 0;
        drops = Array.isArray(said.drops_at_s) ? said.drops_at_s.filter(one => typeof one === 'number') : [];
      } else if (!heard) energy = 0.2;
      heard = true;
    },
    update: dress,
    quality(now) {
      count = now === 'high' ? people.length : now === 'medium' ? 14 : 8;
      floorful.show(count);
      barLight.visible = now !== 'low';
      for (const { own, i, head } of heads) { own.power.value = 0; head.children[head.children.length - 1].visible = now !== 'low' || i % 2 === 0; }
    },
    dispose() { floorful.dispose(); release(root); },
  };
}
