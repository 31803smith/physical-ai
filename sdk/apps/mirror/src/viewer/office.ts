import { reachy } from './reachy';
// The live pose, orbit controls and ring spotlight belong to LampStage. This view
// supplies the room and the final image. All distances are in metres, desk at y=0.
import type { morningPerson } from './person';
import * as T from 'three';
import { Morning, dust, steam } from '../morning';
import { MeshoptDecoder } from 'meshoptimizer/decoder';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
import { ClubBudget, FrameBudget, type Quality } from '../quality';
import { onePass, ownSkinned } from './skinned';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { studio } from '../studio';
import type { StageView, Mount } from './lamp-school/stage';
import morning from './places/morning.json' with { type: 'json' };
import night from './places/night.json' with { type: 'json' };
import { roomBytes } from '../rooms/bytes';
import { finishRoom, prepare, transition } from './rooms/transition';
import { HOME, NIGHT, roomOf, type RoomBuild } from './rooms/index';
import { People } from './people';

const surface = (color: string, roughness = 0.65, metalness = 0) =>
  new T.MeshPhysicalMaterial({ color, roughness, metalness });

function part(parent: T.Object3D, geo: T.BufferGeometry, mat: T.Material, x: number, y: number, z: number) {
  const mesh = new T.Mesh(geo, mat);
  mesh.position.set(x, y, z);
  mesh.castShadow = mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

function box(parent: T.Object3D, mat: T.Material, w: number, h: number, d: number,
             x: number, y: number, z: number, bevel = 0) {
  return part(parent, bevel ? new RoundedBoxGeometry(w, h, d, 2, bevel) : new T.BoxGeometry(w, h, d), mat, x, y, z);
}

// Soft footprints ground the props even when the device has no AO pass.
// These local textures never leave the browser.
function footprint(parent: T.Object3D, width: number, depth: number, round: boolean) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 128;
  const ctx = canvas.getContext('2d')!;
  ctx.filter = 'blur(7px)';
  ctx.fillStyle = 'black';
  ctx.beginPath();
  ctx.roundRect(21, 21, 86, 86, round ? 43 : 7);
  ctx.fill();
  const shade = new T.MeshBasicMaterial({
    map: new T.CanvasTexture(canvas), transparent: true, opacity: 0.46, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
  });
  const shadow = part(parent, new T.PlaneGeometry(width * 1.5, depth * 1.5), shade, 0, 0.0006, 0);
  shadow.rotation.x = -Math.PI / 2;
  shadow.castShadow = shadow.receiveShadow = false;
}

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

// The view through the window and the laptop wallpaper use tiny, local canvases.
function landscape(city: boolean) {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = city ? 512 : 320;
  const ctx = canvas.getContext('2d')!;
  const sky = ctx.createLinearGradient(0, 0, 0, canvas.height);
  sky.addColorStop(0, city ? '#82b7d7' : '#69b9c0');
  sky.addColorStop(0.83, city ? '#fff8ea' : '#ffca91');
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, 512, canvas.height);
  if (city) {
    ctx.filter = 'blur(12px)';
    ctx.fillStyle = '#fffaf1';
    for (let i=0; i<10; i++) {
      ctx.beginPath();
      ctx.ellipse(45*i, 365+20*Math.sin(i), 50, 13+7*Math.cos(i), 0, 0, 2*Math.PI);
      ctx.fill();
    }
    ctx.filter = 'blur(2px)';
    for (let i = 0; i < 10; i++) {
      const y = 448 + Math.sin(i * 8) * 30;
      ctx.fillStyle = i % 2 ? '#bad0d6' : '#d3dfe3';
      ctx.fillRect(i * 32, y, 30, 160);
      ctx.fillStyle = '#fff5d9';
      for (let j = 0; j < 20; j++) {
        if ((j + 3 * i) % 5 < 2) ctx.fillRect(i * 32 + (j % 3) * 8 + 4, y + Math.floor(j / 3) * 12 + 5, 4, 5);
      }
    }
  } else {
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
  }
  const texture = new T.CanvasTexture(canvas);
  texture.colorSpace = T.SRGBColorSpace;
  return texture;
}

function panes() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 256;
  const ctx = canvas.getContext('2d')!;
  ctx.filter = 'blur(5px)';
  ctx.fillStyle = 'white';
  for (let x = 0; x < 2; x++) for (let y = 0; y < 3; y++) ctx.fillRect(x * 128 + 4, y * 85 + 4, 120, 77);
  return new T.CanvasTexture(canvas);
}

class Occlusion extends GTAOPass {
  needsDepthTexture = true;

  setDepthTexture(depth: T.DepthTexture) { this.setGBuffer(depth); }
  override setSize(w: number, h: number) {
    super.setSize(Math.ceil(w/2), Math.ceil(h/2));
  }
}

/** The glow. A pixel that is no number (a shader's slip, on some GPUs only) is left out of what it spreads: one alone
    would black out most of the picture. Told by its bits, as a compiler may take isnan() away. */
class Glow extends UnrealBloomPass {
  constructor(strength: number, radius: number, threshold: number) {
    super(new T.Vector2(1, 1), strength, radius, threshold);
    const first = this.materialHighPassFilter;
    first.fragmentShader = first.fragmentShader.replace('void main() {', `
      float real(float x) { return (floatBitsToUint(x) & 0x7f800000u) == 0x7f800000u ? 0. : x; }
      void main() {`).replace('vec4 texel = texture2D( tDiffuse, vUv );', `vec4 texel = texture2D( tDiffuse, vUv );
        texel = vec4(real(texel.r), real(texel.g), real(texel.b), real(texel.a));`);
  }
}

export class Office implements StageView {
  private readonly morningFrame = { height: 0.308, width: 0.365, offset: 0.26, centerY: 0.155 };
  // A guest approaching the DJ must not swing the camera across the booth.
  // A stable overview still leaves manual orbit, zoom and authored shots alone.
  private readonly booth = { x: -.16, z: -.22, azimuth: -.1, down: .87 };
  private readonly liveFrame = { height: .285, width: .245, offset: 0, centerY: .166, front: true };
  /** How much of the room shows around the lamp: 1 is Mirror's own frame; more steps the camera back. The mirror
      shows the room behind its panes and chat, so it stands further back and lets more of the room in. */
  roomy = 1;
  get framing() {
    if (this.asked === 'live') return this.liveFrame;
    const { height, width, offset, centerY } = this.morningFrame, { back, up, see } = this.build?.view ?? { back: 1, up: 0 }, k = this.roomy * back;
    const room = roomOf(this.asked);
    const booth = !this.build?.view?.overview && see && (this.asked === 'dj-club' || (room && 'club' in room && room.club));
    // Fit the full span from the left deck to the water bottle even beside
    // the panes. An elevated sightline clears the three request positions.
    if (booth) return { width: .725 * back, height: .67 * back, centerY: .32 + up, offset, see, overview: this.booth };
    return { height: height * k, width: width * k, offset, centerY: centerY + 0.06 * (k - 1) + up,
      see, overview: this.build?.view?.overview };
  }
  readonly hdr: boolean;
  private readonly software: boolean;
  private furnished!: (ok: boolean) => void;
  private roomReady = new Promise<boolean>(resolve => { this.furnished = resolve; });
  /** The built-in morning office: hidden in Live and while a room pack is shown. */
  private scenery = new T.Group();
  private studio?: ReturnType<typeof studio>;
  private mount!: Mount;
  /** The room pack shown, the id asked for last (a slow pack must not land after a newer choice) and the one drawn. */
  private build?: RoomBuild;
  private builtAt = 0;
  private request = 0;
  waitForGuests = false;
  get openingDone() {
    return !this.afterRoomDraw && !this.renderer.domElement.dataset.loading;
  }

  private afterRoomDraw?: () => void;
  private asked = '';
  private shown = '';
  private environments = new Map<string, Promise<T.DataTexture>>();
  private listening: (() => void)[] = [];
  /** Read a bus topic until the returned function is called. Rooms' `topics` go through it (listen). */
  private subscribe?: (topic: string, on: (message: unknown) => void) => () => void;
  /** The bus the rooms hear (none: they hear nothing). A room already drawn hears the new one at once. */
  listen(subscribe?: Office['subscribe']) { this.subscribe = subscribe; this.hear(); }
  private hear() {
    for (const stop of this.listening.splice(0)) stop();
    const build = this.build;
    for (const topic of build?.topics ?? []) {
      if (reachy && (topic === 'light/state' || topic === 'light/drawn')) {
        build?.onTopic?.(topic, { on: false });
        continue;
      }
      const stop = this.subscribe?.(topic, message => build?.onTopic?.(topic, message));
      if (stop) this.listening.push(stop);
    }
  }
  /** The room now drawn, once it is ready. */
  get room() { return this.shown; }
  private live = false;
  /** The home office at night: moonlight through the window, the laptop's glow. */
  private night = false;
  private screenGlow = new T.PointLight(night.screen, 0, 1.4, 1.6);
  private windows = panes();
  private loadingPerson?: ReturnType<typeof morningPerson>;
  private person?: Awaited<ReturnType<typeof morningPerson>>;
  private personTime = 0;
  /** The sim's people in the room (people.ts): the page gives them sim/scene and sim/stage. */
  people?: People;

  async placePerson(action = 'type') {
    if (!await this.roomReady || this.disposed) throw Error('Morning room unavailable');
    const { morningPerson } = await import('./person');
    this.loadingPerson ??= morningPerson(this.scenery, this.renderer, action, () => this.disposed);
    try {
      return this.person = await this.loadingPerson;
    } catch (error) {
      this.loadingPerson = undefined;
      throw error;
    }
  }

  private scene!: T.Scene;
  private pickCamera!: T.PerspectiveCamera;

  /** Where a bubble about `id` goes on the canvas (a person's head, or the lamp's for null), in CSS pixels in the window
      (as getBoundingClientRect); null when they are not drawn or are off the picture. */
  screenOf(id: string | null): { x: number; y: number } | null {
    const at = this.live && id ? null : this.people?.over(id);
    if (!at || !this.pickCamera) return null;
    const seen = at.project(this.pickCamera), box = this.renderer.domElement.getBoundingClientRect();
    if (seen.z > 1 || Math.abs(seen.x) > 1 || Math.abs(seen.y) > 1) return null;
    return { x: box.left + (seen.x + 1) / 2 * box.width, y: box.top + (1 - seen.y) / 2 * box.height };
  }

  onHead(x: number, y: number, bone: string) {
    const head = this.scene.getObjectByName(bone);
    if (!head) return false;
    const ray = new T.Raycaster();
    ray.setFromCamera(new T.Vector2(x, y), this.pickCamera);
    return ray.intersectObject(head, true).length > 0;
  }
  private renderer!: T.WebGLRenderer;
  private ao?: Occlusion;
  private air?: Morning;
  private bloom?: UnrealBloomPass;
  private motes = dust();
  private plume = steam();
  private drift = true;
  afterDraw?: (canvas: HTMLCanvasElement) => void;
  /** Skip drawing: the last picture stays on screen (the clip panel covers it). */
  resting = false;
  /** Draw every refresh while a recording follows the room. */
  private recording = false;
  // The crowd, loose objects and decks move even while the arm holds still.
  get busy() { return this.recording || !!roomOf(this.asked)?.loose; }
  set busy(value: boolean) { this.recording = value; }
  clubFrame?: (root: T.Object3D) => void;
  private lightStarted = performance.now();
  private lastFrame = performance.now();
  private head?: T.Object3D;
  headBone = "";
  private eye = new T.Vector3();
  private motion = matchMedia('(prefers-reduced-motion: reduce)');
  private lighting?: T.DataTexture;
  private disposed = false;
  private key = new T.SpotLight('#ffdcb0', 3.2, 0, 0.20, 0.25, 0);
  private wall = surface('#ffffff', 0.94);
  private floor = surface('#a98a68', 0.70);
  private desk!: T.MeshPhysicalMaterial;
  private sky = new T.MeshBasicMaterial({ map: landscape(true) });
  private display = new T.MeshPhysicalMaterial({ color:'#141925', roughness:0.2, emissive:0xffffff, emissiveMap:landscape(false) });
  readonly loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  private level: Quality;
  private fixed: boolean;
  private budget = new FrameBudget();
  private settleUntil = 0;

  constructor(canvas: HTMLCanvasElement) {
    const gl = canvas.getContext('webgl2', { antialias: true, alpha: false, powerPreference: 'high-performance' });
    const info = gl?.getExtension('WEBGL_debug_renderer_info');
    const software = info && /swiftshader|llvmpipe|software rasterizer/i.test(gl!.getParameter(info.UNMASKED_RENDERER_WEBGL));
    const forced = new URLSearchParams(location.search).get('quality');
    this.fixed = forced === 'low' || forced === 'medium' || forced === 'high';
    this.software = !!software && !this.fixed;
    this.hdr = !!gl?.getExtension('EXT_color_buffer_float') && forced !== 'low' && (!software || this.fixed);
    this.level = this.hdr ? forced === 'medium' ? 'medium' : 'high' : 'low';
  }

  get pixelRatio() {
    if (!this.fixed && this.budget instanceof ClubBudget && this.level === 'low') return this.budget.constrained ? .65 : .85;
    return this.level === 'high' ? 2 : this.level === 'medium' ? 1.25 : 1;
  }

  furnish(scene: T.Scene, renderer: T.WebGLRenderer, camera: T.PerspectiveCamera, wood: T.Texture, mount: Mount) {
    this.scene = scene;
    this.pickCamera = camera;
    this.renderer = renderer;
    this.people = new People(scene, renderer);
    const stopDrift = () => { this.drift = false; };
    renderer.domElement.addEventListener('pointerdown', stopDrift, {once:true});
    renderer.domElement.addEventListener('wheel', stopDrift, {once:true, passive:true});
    this.sky.map!.wrapS = T.MirroredRepeatWrapping;
    this.desk = new T.MeshPhysicalMaterial({ map: wood, roughness: 0.55 });
    scene.add(this.scenery);
    this.mount = mount;
    const fallback = box(this.scenery, this.desk, 1.56, 0.034, 0.76, 0, -0.017, 0, 0.006);
    // Let the core page draw its first frame before loading the art pack.
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (this.disposed) return;
      this.loader.load('/room.glb', ({scene: room}) => {
        if (this.disposed) return;
        arrange(room, this.display);
        this.scenery.add(room, this.plume);
        this.furnished(true);
        fallback.visible = false;
        renderer.domElement.dataset.room = 'ready';

      }, undefined, error => {
        this.furnished(false);
        renderer.domElement.dataset.room = 'fallback';
        console.warn('Could not load the desk', error);
      });
      // CPU renderers stall on the panorama convolution. Keep the existing
      // hemisphere fill instead and let the requested room draw immediately.
      if (this.software) {
        renderer.domElement.dataset.environment = 'fallback';
        return;
      }
      new HDRLoader().load('/daylight.hdr', map => {
        if (this.disposed) { map.dispose(); return; }
        map.mapping = T.EquirectangularReflectionMapping;
        this.lighting = map;
        if (!this.build) this.daylight();
        scene.remove(fill);
        renderer.domElement.dataset.environment = 'daylight';
      }, undefined, () => { renderer.domElement.dataset.environment = 'fallback'; });
    }));
    box(this.scenery, this.floor, 12, 0.04, 10, 0, -0.75, 0);
    const trim = surface('#ede8de');
    box(this.scenery, this.wall, 14, 6, 0.04, 0, 1, -0.41).castShadow = false;
    const x = -1.21, w = 1.32;
    part(this.scenery, new T.PlaneGeometry(w, 1.45), this.sky, x, 0.89, -0.38).castShadow = false;
    for (const dx of [-w/2, 0, w/2]) box(this.scenery, trim, 0.038, 1.48, 0.055, x+dx, 0.89, -0.36);
    for (const y of [0.16,0.65,1.14,1.61]) box(this.scenery, trim, w+0.05, 0.036, 0.07, x, y, -0.36);
    box(this.scenery, trim, w+0.1, 0.034, 0.135, x, 0.14, -0.32, 0.005);
    scene.fog = null;
    // Remain usable if an older bridge lacks the panorama.
    const fill = new T.HemisphereLight(0xfff8ed, 0xc4a083, 1.35);
    scene.add(fill);
    Object.assign(this.key.shadow.camera, { near: 2, far: 10 });
    Object.assign(this.key.shadow, { bias: -0.0004, normalBias: 0.02, radius: 3 });
    scene.add(this.key, this.key.target);
    this.screenGlow.position.set(-0.116, 0.16, -0.05);
    this.scenery.add(this.screenGlow);
    this.scenery.add(this.motes);
    if (this.hdr) {
      this.air = new Morning(camera);
      this.bloom = new Glow(0.04, 0.6, 1.5);
      const ao = this.ao = new Occlusion(scene, camera, 1, 1);
      ao.blendIntensity = 1;
      ao.updateGtaoMaterial({ radius: 0.08, distanceExponent: 1, thickness: 1, distanceFallOff: 1, scale: 1, samples: 16 });
      ao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 4, radiusExponent: 1, rings: 2, samples: 16 });
    }
    this.quality(this.level);
    this.select(HOME);
  }

  private shadowFrame = 0;

  private quality(level: Quality) {
    this.level = level;
    this.renderer.domElement.dataset.quality = level;
    this.notice();
    // Changing the light or shadow count recompiles every lit material.
    // Thin shadow updates instead and keep the club's existing lights.
    const club = this.budget instanceof ClubBudget && this.hdr && !this.fixed;
    const lights: T.Light[] = [];
    if (club && level === 'low') this.build?.root.traverseVisible(node => {
      if (node instanceof T.Light) lights.push(node);
    });
    this.renderer.shadowMap.enabled = club || level !== 'low';
    this.key.castShadow = this.renderer.shadowMap.enabled;
    this.shadowFrame = 0;
    this.key.shadow.map?.dispose();
    this.key.shadow.map = null;
    this.key.shadow.mapSize.setScalar(level === 'high' ? 2048 : level === 'medium' ? 1024 : 512);
    this.motes.geometry.setDrawRange(0, level === 'high' ? 250 : level === 'medium' ? 80 : 60);
    if (this.ao && this.air && this.bloom) {
      this.bloom.enabled = level === 'high';
      const basic = level === 'low' || (this.budget instanceof ClubBudget && level === 'medium');
      this.renderer.setEffects(basic ? [] : [this.ao, this.air, this.bloom]);
    }
    this.build?.quality?.(level);
    for (const light of lights) light.visible = true;
  }

  private notice() {
    const canvas = this.renderer.domElement;
    if (this.budget instanceof ClubBudget && !this.fixed && this.level !== 'high') {
      canvas.dataset.reduced = this.level;
    } else delete canvas.dataset.reduced;
  }

  private daylight() {
    if (!this.lighting) return;
    this.scene.environment = this.lighting;
    this.scene.environmentIntensity = (this.hdr ? 0.58 : 0.86) * (this.night && !this.build ? night.environment / 0.58 : 1);
    this.scene.environmentRotation.y = 2.9;
  }

  private environment(url: string) {
    let map = this.environments.get(url);
    if (!map) {
      map = roomBytes(url).then(async bytes => {
        const local = URL.createObjectURL(new Blob([bytes]));
        try { return await new HDRLoader().loadAsync(local); }
        finally { URL.revokeObjectURL(local); }
      }).then(texture => {
        texture.mapping = T.EquirectangularReflectionMapping;
        return texture;
      });
      this.environments.set(url, map);
      void map.catch(() => this.environments.delete(url));
    }
    return map;
  }

  private leave() {
    for (const stop of this.listening.splice(0)) stop();
    if (!this.build) return;
    this.build.root.removeFromParent();
    this.build.dispose();
    this.build = undefined;
    if (this.budget instanceof ClubBudget) {
      this.budget = new FrameBudget();
      this.quality(this.level);
    }
  }

  /** Show a room by its place id: the morning office, Live, or a lazy pack from src/rooms. Unknown ids are ignored,
      and a pack that fails to load leaves the room before it. */
  select(id: string, refresh = false) {
    const room = roomOf(id);
    if ((!room && id !== 'live') || (!refresh && id === this.asked) || !this.scene) return;
    this.asked = id;
    if (!refresh) this.people?.clear();
    const request = ++this.request;
    this.afterRoomDraw = undefined;
    if (room?.load) {
      const update = transition(room);
      const canvas = this.renderer.domElement;
      canvas.dataset.loading = id;
      const current = () => !this.disposed && this.request === request;
      prepare(room, n => { if (current()) update(n); })
        .then(module => current() && module ? module.build({ scene: this.scene, renderer: this.renderer, camera: this.pickCamera, loader: this.loader, hdr: this.hdr, quality: this.level }) : undefined)
        .then(async build => {
          // The lamp and guests can draw even when the room itself is empty.
          // Count only a room mesh rendered by the main camera in a check.
          const query = new URLSearchParams(location.search);
          const checking = query.has('checkRoom');
          if (current() && build?.root?.isObject3D && room.loose && !(checking && query.has('exportPhysics'))) {
            for (const name of room.loose) {
              const matches = build.root.children.filter(child => child.name === name);
              if (matches.length !== 1) {
                build.dispose();
                throw new Error(`physics.json loose "${name}" needs one direct child of root named "${name}" in room/${id}.ts. Found ${matches.length}.`);
              }
            }
          }
          if (current() && checking) {
            if (!build?.root?.isObject3D || typeof build.dispose !== 'function') {
              throw new Error('build(ctx) must return a Three.js root and dispose()');
            }
            const currentCamera = this.pickCamera;
            const seen = new Set<string>();
            canvas.dataset.drawnLoose = '[]';
            build.root.traverse(object => {
              if (!(object instanceof T.Mesh)) return;
              let owner: T.Object3D = object;
              while (owner.parent && owner.parent !== build.root) owner = owner.parent;
              const loose = room.loose?.has(owner.name) ? owner.name : undefined;
              const after = object.onAfterRender;
              object.onAfterRender = function (...args) {
                after.apply(this, args);
                if (args[2] === currentCamera && args[4].opacity > 0 && args[3].attributes.position?.count) {
                  if (loose && !seen.has(loose)) {
                    seen.add(loose);
                    canvas.dataset.drawnLoose = JSON.stringify([...seen]);
                  }
                  if (canvas.dataset.drawn !== id) canvas.dataset.drawn = id;
                }
              };
            });
            const tick = build.update;
            if (tick) build.update = function (time, dt) {
              try { tick.call(this, time, dt); }
              catch (error) { console.error('Room update failed', error); throw error; }
            };
          }
          if (!build) return;
          if (current()) update(80);
          const env = build.environment && !this.software
            ? await this.environment(build.environment.url).catch(() => undefined) : undefined;
          // (its materials steady while it is drawn, so three.js never works their programs out again: skinned.ts)
          ownSkinned(build.root);
          onePass(build.root);
          // Compile the room's materials before it is shown, so the switch itself doesn't stall the frame.
          if (!this.software) await this.renderer.compileAsync(build.root, this.pickCamera, this.scene).catch(() => undefined);
          if (!current()) { build.dispose(); return; }
          this.leave();
          this.live = false;
          this.scenery.visible = false;
          if (this.studio) this.studio.group.visible = false;
          this.scene.fog = null;
          if (this.air) this.air.enabled = false;
          if (this.bloom) this.bloom.strength = .04;
          this.build = build;
          this.builtAt = performance.now();
          // A new room's first seconds (uploads, the first frames of each pass) say nothing about its steady cost.
          const club = id === 'dj-club' || ('club' in room && room.club);
          this.budget = club ? new ClubBudget() : new FrameBudget();
          this.settleUntil = this.builtAt + (club ? 1000 : 3000);
          this.scene.add(build.root);
          this.furnishRoom(build, env);
          if (club) this.quality(this.level);
          else build.quality?.(this.level);
          this.hear();
          this.shown = canvas.dataset.place = id;
          this.afterRoomDraw = () => {
            update(100);
            finishRoom();
          };
        }).catch(error => {
          console.warn(`Could not load the room ${id}`, error);
          if (!current()) return;
          room.onError?.(error);
          this.asked = this.shown;
          window.dispatchEvent(new CustomEvent('mirror:room-error', {detail: this.shown}));
          finishRoom(true);
        })
        .finally(() => { if (current()) delete canvas.dataset.loading; });
      return;
    }
    finishRoom();
    delete this.renderer.domElement.dataset.loading;
    this.leave();
    this.shown = id;
    this.night = id === NIGHT;
    this.daylight();
    this.key.visible = true;
    this.live = id === 'live';
    this.scenery.visible = !this.live;
    if (this.live && !this.studio) {
      const { base, forward, width, foot } = this.mount;
      this.studio = studio(base, forward, width, foot);
      this.scene.add(this.studio.group);
    }
    if (this.studio) this.studio.group.visible = this.live;
    this.scene.fog = this.live && this.studio ? this.studio.fog : null;
    if (this.air) this.air.enabled = !this.live;
    if (this.bloom) this.bloom.strength = this.live ? .18 : .04;
    this.key.map = this.live ? null : this.windows;
    this.renderer.domElement.dataset.place = id;
    this.scene.background = new T.Color(morning.sky);
    this.renderer.toneMapping = this.hdr ? T.AgXToneMapping : T.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = morning.exposure;
    this.sky.color.fromArray([1.18, 1.52, 1.9]);
    this.wall.color.set(morning.wall);
    this.desk.color.set('#b98d63');
    this.key.color.set(morning.sun);
    this.key.intensity = morning.sunlight;
    this.key.position.set(-2.3, 2.3, -2.9);
    this.key.target.position.set(-0.85, 0, 0);
    this.key.angle = 0.14;
    this.key.penumbra = 0.20;
    if (this.live) {
      this.scene.background = new T.Color('#c4d0d8');
      this.key.color.set('#fff5e8');
      this.key.position.set(1.1, 2.9, 2.3);
      this.key.target.position.copy(this.mount.base);
      this.key.angle = .42;
      this.key.penumbra = .9;
    }
    this.display.emissiveIntensity = this.hdr ? 2.2 : 0.96;
    this.screenGlow.intensity = this.night ? night.glow : 0;
    this.motes.visible = !this.night;
    if (this.night) {
      this.scene.background = new T.Color(night.sky);
      this.renderer.toneMappingExposure = night.exposure;
      this.sky.color.fromArray(night.window);
      this.wall.color.set(night.wall);
      this.desk.color.set(night.desk);
      this.key.color.set(night.moon);
      this.key.intensity = night.moonlight;
      this.key.position.set(-2.6, 2.9, -2.6);
      this.key.angle = 0.2;
      this.key.penumbra = 0.35;
      this.display.emissiveIntensity = this.hdr ? 3 : 1.3;
    }
  }

  private furnishRoom(build: RoomBuild, env?: T.DataTexture) {
    this.scene.background = new T.Color(build.sky ?? '#20242a');
    this.renderer.toneMapping = this.hdr ? T.AgXToneMapping : T.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = build.exposure ?? 1;
    if (env) {
      this.scene.environment = env;
      this.scene.environmentIntensity = (build.environment?.intensity ?? 0.6) * (this.hdr ? 1 : 1.4);
      this.scene.environmentRotation.y = build.environment?.rotation ?? 0;
    } else this.daylight();
    const sun = build.sun;
    this.key.visible = !!sun;
    if (!sun) return;
    this.key.color.set(sun.color);
    this.key.intensity = sun.intensity * (this.hdr ? 1 : 0.31);
    this.key.position.set(...sun.position);
    this.key.target.position.set(...sun.target);
    this.key.angle = sun.angle;
    this.key.penumbra = sun.penumbra ?? 0.3;
    this.key.map = sun.panes ? this.windows : null;
  }

  render(renderer: T.WebGLRenderer, scene: T.Scene, camera: T.PerspectiveCamera, idleSkips = 0) {
    if (this.resting) return;
    // No need to draw the temporary office behind the opening card on the CPU.
    if (this.software && renderer.domElement.dataset.loading && !this.build) return;
    const start = performance.now();
    if (!this.live && !this.build) this.person?.update((start - this.personTime) / 1000);
    if (!this.live) this.people?.update((start - this.personTime) / 1000);
    this.personTime = start;
    if (this.headBone) this.head ??= scene.getObjectByName(this.headBone);
    const t = this.motion.matches ? 0 : (start - this.lightStarted) / 1000;
    if (this.build) {
      this.clubFrame?.(this.build.root);
      this.build.update?.(this.motion.matches ? 0 : (start - this.builtAt) / 1000, Math.min(0.1, (start - this.lastFrame) / 1000));
      // The shafts of sun belong to the morning office's window.
      this.air?.focus(camera, this.level === 'high', this.head, 0);
    } else {
      const phase = t % 56;
      const cloud = T.MathUtils.smoothstep(phase, 30, 36) - T.MathUtils.smoothstep(phase, 43, 49);
      const sun = 1 - 0.30 * cloud;
      this.key.intensity = this.live ? 2.1 : this.night ? night.moonlight * (this.hdr ? 1 : 0.31) : (this.hdr ? morning.sunlight : 5) * sun;
      this.air?.focus(camera, this.level === 'high', this.head, this.live ? 0 : this.night ? 0.12 : sun);
    }
    this.lastFrame = start;
    this.plume.material.uniforms.seconds.value = t;
    this.motes.material.uniforms.seconds.value = t;
    this.sky.map!.offset.x = .11 * Math.sin(.026*t);
    this.eye.copy(camera.position);
    if (!this.live && this.drift && t) camera.translateX(.014 * Math.sin(.19*t));
    const shadows = renderer.shadowMap;
    const auto = shadows.autoUpdate;
    if (this.budget instanceof ClubBudget && this.level === 'low' && this.shadowFrame++ % 3) {
      shadows.autoUpdate = false;
    }
    try { renderer.render(scene, camera); }
    finally { shadows.autoUpdate = auto; }
    // Keep the opening picture until the first fully populated frame has
    // rendered. A disconnected simulator or stalled asset must not trap it.
    if (this.afterRoomDraw && (!this.waitForGuests || this.people?.openingReady() || start - this.builtAt >= 10_000)) {
      const done = this.afterRoomDraw;
      this.afterRoomDraw = undefined;
      done();
    }
    this.afterDraw?.(renderer.domElement);
    camera.position.copy(this.eye);
    camera.updateMatrixWorld();
    if (!this.hdr || this.fixed) return;
    if (document.hidden || start < this.settleUntil) return this.budget.skip(start);
    const next = this.budget.sample(start, performance.now() - start, this.level, idleSkips);
    if (this.level !== next) this.quality(next);
  }

  dispose() {
    this.leave();
    this.key.shadow.dispose();
    this.windows.dispose();
    this.furnished(false);
    this.disposed = true;
    this.people?.dispose();
    this.lighting?.dispose();
    for (const map of this.environments.values()) void map.then(tex => tex.dispose(), () => {});
    this.ao?.gtaoMaterial.dispose();
    this.ao?.blendMaterial.dispose();
    this.ao?.dispose();
    this.air?.dispose();
    this.bloom?.dispose();
  }
}
