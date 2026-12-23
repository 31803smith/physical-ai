// A bedtime story in cut paper. A giant pop-up book lies open on the clouds. The robot stands on its left page and
// a shadow theatre folds up out of the middle: the robot's own light throws the shadows of the paper figures onto the
// screen, so moving the light moves the story.
// Browser JavaScript. Metres, +Y up, +Z toward the open front, the page the robot stands on at y = 0.

// Inside the book, x runs from the robot to the screen and z to the robot's right. The book is turned 20 degrees.
const LAMP = [-0.42, 0, -0.1], TURN = 20 * Math.PI / 180;
const STAGE = 0.24, SCREEN = 0.56, SCALE = 1.6;
const FRONT = 0.25, BACK = 0.31;
// What stands where on the stage in each scene: figure -> [far, side, raised, size].
const SCENES = {
  home: { house: [BACK, 0.2], dragon: [FRONT, 0.05] },
  forest: { tree: [BACK, 0.02], dragon: [FRONT, 0.15] },
  bridge: { bridge: [FRONT, 0.1], dragon: [0.268, 0.1, 0.036] },
  owl: { owl: [FRONT, 0.02], dragon: [FRONT, 0.13], tree: [BACK, 0.26] },
  wolf: { dragon: [FRONT, 0.015], wolf: [FRONT, 0.16] },
  'home-again': { house: [BACK, 0.21], dragon: [FRONT, 0.075], wolf: [FRONT, -0.03, 0, 0.6] },
};
const COLOURS = { house: '#e8743b', dragon: '#2fae7a', tree: '#2f8f62', bridge: '#c98a4b', owl: '#9a6fd0', wolf: '#6f7fb0' };

// Leo sits beyond the far edge of the book, so his face and the screen are both in the picture.
const LEO = [-0.78, 0.015, -0.72, 40 * Math.PI / 180];
// The middle of the paper landscape around the book, and the way the opening picture looks.
const MIDDLE = [-0.3, -0.12], AHEAD = 0.5;

export function build({ kit, THREE }) {
  const root = kit.root;
  const random = (seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647)(20261223);
  const between = (low, high) => low + random() * (high - low);

  // ---- Paper ------------------------------------------------------------------------------------------------------
  const canvas = (w, h, draw) => {
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    draw(c.getContext('2d'), w, h);
    const texture = new THREE.CanvasTexture(c);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.anisotropy = 8;
    return texture;
  };
  const grain = canvas(512, 512, (g, w, h) => {
    const image = g.createImageData(w, h);
    for (let i = 0; i < image.data.length; i += 4) {
      const v = 236 + random() * 19;
      image.data.set([v, v, v, 255], i);
    }
    g.putImageData(image, 0, 0);
    for (let i = 0; i < 1500; i++) {
      g.strokeStyle = i % 2 ? 'rgba(255,255,255,.22)' : 'rgba(120,110,130,.10)';
      g.lineWidth = between(0.6, 1.6);
      const x = random() * w, y = random() * h, a = random() * 7, l = between(5, 26);
      g.beginPath(); g.moveTo(x, y);
      g.quadraticCurveTo(x + Math.cos(a) * l / 2 + between(-4, 4), y + Math.sin(a) * l / 2 + between(-4, 4), x + Math.cos(a) * l, y + Math.sin(a) * l);
      g.stroke();
    }
  });
  grain.wrapS = grain.wrapT = THREE.RepeatWrapping;
  grain.repeat.set(2.5, 2.5);
  const papers = new Map();
  const paper = (color, more = {}) => {
    const key = color + JSON.stringify(more);
    if (!papers.has(key)) papers.set(key, new THREE.MeshStandardMaterial({ color, map: grain, bumpMap: grain, bumpScale: 0.6, roughness: 0.94, ...more }));
    return papers.get(key);
  };
  const lighter = (color, by) => '#' + new THREE.Color(color).lerp(new THREE.Color('#ffffff'), by).getHexString();
  const shade = (mesh) => { mesh.castShadow = mesh.receiveShadow = true; return mesh; };
  /** A shape cut out of thick paper, with its pale cut edge. */
  const cut = (shape, color, thick = 0.008, edge = 0.45) =>
    shade(new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: thick, bevelEnabled: false, curveSegments: 20 }), [paper(color), paper(lighter(color, edge))]));
  const shapeOf = (points) => new THREE.Shape(points.map(p => new THREE.Vector2(...p)));
  const star = (r, inner = 0.48) => shapeOf(Array.from({ length: 10 }, (_, i) => {
    const a = Math.PI / 2 + i * Math.PI / 5, q = i % 2 ? r * inner : r;
    return [Math.cos(a) * q, Math.sin(a) * q];
  }));
  const pine = (w, h, tiers = 4) => {
    const right = [[w * 0.09, 0], [w * 0.09, h * 0.12]];
    for (let i = 0; i < tiers; i++) {
      const y = h * (0.12 + 0.88 * i / tiers), reach = w / 2 * (1 - i / (tiers + 0.35));
      right.push([reach, y - h * 0.015], [reach * 0.42, y + 0.88 * h / tiers * 0.86]);
    }
    right.pop();
    return shapeOf([...right, [0, h], ...right.slice().reverse().map(([x, y]) => [-x, y])]);
  };
  const cloud = (w, h, bumps = 5) => {
    const s = new THREE.Shape();
    s.moveTo(-w / 2, 0);
    for (let i = 0; i < bumps; i++) {
      const x = -w / 2 + w * (i + 0.5) / bumps, r = w / bumps / 2, tall = h * Math.sin(Math.PI * (i + 0.7) / (bumps + 0.4));
      s.absellipse(x, 0, r * 1.02, Math.max(tall, h * 0.3), Math.PI, 0, true, 0);
    }
    s.lineTo(w / 2, -h * 0.14);
    s.lineTo(-w / 2, -h * 0.14);
    return s;
  };

  // ---- The landscape: sheets of paper standing one behind the other in a ring --------------------------------------
  const world = new THREE.Group();
  const spot = (r, a, y) => [MIDDLE[0] + r * Math.sin(a), y, MIDDLE[1] - r * Math.cos(a)];
  const FROM = -2.15, TO = 1.75, FOOT = -1.3;
  /** One sheet: `height(metres along it)` is its cut top edge. Darker at the foot, like paper in mist upside down. */
  function sheet(r, color, height, foot = '#141a48') {
    const n = 420, thick = 0.014;
    const at = [], tint = [], uv = [], index = [], rim = [], rimIndex = [], rimUv = [];
    const top = new THREE.Color('#ffffff'), low = new THREE.Color(foot).multiplyScalar(1).lerp(new THREE.Color('#ffffff'), 0.25);
    for (let i = 0; i <= n; i++) {
      const a = FROM + (TO - FROM) * i / n, s = a * r, h = height(s);
      const cols = [[FOOT, low], [h - 0.35 < FOOT ? FOOT + 0.01 : h - 0.35, low.clone().lerp(top, 0.45)], [h, top]];
      for (const [y, c] of cols) { at.push(...spot(r, a, y)); tint.push(c.r, c.g, c.b); uv.push(s, y); }
      rim.push(...spot(r, a, h), ...spot(r - thick, a, h), ...spot(r - thick, a, h - 0.006));
      rimUv.push(s, 0, s, 0.01, s, 0.02);
      if (i < n) for (const [k, list] of [[i * 3, index], [i * 3, rimIndex]]) for (const j of [0, 1]) list.push(k + j, k + j + 3, k + j + 1, k + j + 1, k + j + 3, k + j + 4);
    }
    const face = new THREE.BufferGeometry();
    face.setAttribute('position', new THREE.Float32BufferAttribute(at, 3));
    face.setAttribute('color', new THREE.Float32BufferAttribute(tint, 3));
    face.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    face.setIndex(index); face.computeVertexNormals();
    const edge = new THREE.BufferGeometry();
    edge.setAttribute('position', new THREE.Float32BufferAttribute(rim, 3));
    edge.setAttribute('uv', new THREE.Float32BufferAttribute(rimUv, 2));
    edge.setIndex(rimIndex); edge.computeVertexNormals();
    world.add(shade(new THREE.Mesh(face, paper(color, { vertexColors: true, side: THREE.DoubleSide }))),
      shade(new THREE.Mesh(edge, paper(lighter(color, 0.38), { side: THREE.DoubleSide }))));
  }
  const waves = (base, ...parts) => s => parts.reduce((y, [size, length, shift]) => y + size * Math.sin(s / length * Math.PI * 2 + shift), base);
  const puffs = (base, r, low, high) => {
    const list = [];
    for (let s = FROM * r - 0.3; s < TO * r + 0.3;) { const size = between(low, high); list.push([s, size, between(-0.05, 0.07)]); s += size * between(1.05, 1.45); }
    return s => list.reduce((y, [c, size, up]) => Math.abs(s - c) < size ? Math.max(y, base + up + Math.sqrt(size * size - (s - c) ** 2) * 0.85) : y, base - 0.05);
  };
  const stand = (mesh, r, a, y, lean = 0) => { mesh.position.set(...spot(r, a, y)); mesh.rotation.set(0, -a, lean, 'YXZ'); world.add(mesh); return mesh; };

  // The sky, and the moon in its rings of paler and paler paper.
  const heaven = canvas(16, 512, (g, w, h) => {
    const fade = g.createLinearGradient(0, 0, 0, h);
    for (const [k, c] of [[0, '#080d36'], [0.35, '#141858'], [0.55, '#30277c'], [0.67, '#6d3f94'], [0.77, '#c4668c'], [1, '#ee9d7c']]) fade.addColorStop(k, c);
    g.fillStyle = fade; g.fillRect(0, 0, w, h);
  });
  const sky = new THREE.Mesh(new THREE.CylinderGeometry(3.5, 3.5, 4.6, 96, 1, true), new THREE.MeshBasicMaterial({ map: heaven, side: THREE.BackSide }));
  sky.position.set(MIDDLE[0], 1.2, MIDDLE[1]);
  world.add(sky);
  const MOON = [0.3, 0.52];
  [[0.78, '#2f2b7c'], [0.6, '#4a3b94'], [0.45, '#7a59ac'], [0.33, '#ffe9b8']].forEach(([r, c], i) => {
    const disc = cut(new THREE.Shape().absarc(0, 0, r, 0, Math.PI * 2), c, 0.012, 0.3);
    if (i === 3) disc.material = [paper(c, { emissive: '#ffcf7a', emissiveIntensity: 0.75 }), paper('#fff6dc', { emissive: '#ffcf7a', emissiveIntensity: 0.6 })];
    stand(disc, 3.42 - i * 0.05, MOON[0], MOON[1]);
  });
  for (const [x, y, r] of [[-0.1, 0.08, 0.06], [0.09, -0.07, 0.085], [0.12, 0.13, 0.035], [-0.07, -0.15, 0.04]]) {
    const crater = new THREE.Mesh(new THREE.CircleGeometry(r, 40), paper('#f3cf8f', { emissive: '#e8a85a', emissiveIntensity: 0.5 }));
    stand(crater, 3.42 - 0.15, MOON[0], MOON[1] + y); crater.translateX(x); crater.translateZ(0.02);
  }

  sheet(3.1, '#6a4fa6', waves(-0.12, [0.17, 2.3, 0.6], [0.07, 0.9, 2]), '#7a5ab8');
  sheet(2.8, '#4d4296', waves(-0.24, [0.13, 1.9, 3.1], [0.05, 0.7, 1]), '#5a4aa8');
  sheet(2.5, '#3a3a86', waves(-0.36, [0.1, 1.7, 5.2], [0.03, 0.5, 0]));
  const hill = waves(-0.36, [0.1, 1.7, 5.2], [0.03, 0.5, 0]);
  sheet(2.15, '#2a3478', waves(-0.52, [0.08, 1.5, 1.2], [0.03, 0.45, 2]));
  const wood = waves(-0.52, [0.08, 1.5, 1.2], [0.03, 0.45, 2]);
  // Pines on two of the hills, and a village with its windows lit.
  for (let i = 0; i < 46; i++) {
    const a = FROM + (TO - FROM) * (i + between(0.1, 0.9)) / 46, h = between(0.2, 0.42);
    stand(cut(pine(h * between(0.46, 0.58), h, 4), ['#2d3a86', '#333f90', '#27337a'][i % 3], 0.008, 0.3), 2.5 - 0.03 - 0.012 * (i % 3), a, hill(a * 2.5) - 0.04, between(-0.04, 0.04));
  }
  for (let i = 0; i < 40; i++) {
    const a = FROM + (TO - FROM) * (i + between(0.1, 0.9)) / 40, h = between(0.24, 0.5);
    stand(cut(pine(h * between(0.46, 0.56), h, 5), ['#1f3f78', '#1b3569', '#24487f'][i % 3], 0.008, 0.3), 2.15 - 0.03 - 0.014 * (i % 3), a, wood(a * 2.15) - 0.05, between(-0.05, 0.05));
  }
  const pane = new THREE.MeshBasicMaterial({ color: '#ffc861' });
  [-1.7, -1.2, -0.62, -0.05, 0.1, 0.66, 0.79, 0.93, 1.4].forEach((a, i) => {
    const w = 0.15 + 0.03 * (i % 3), h = 0.13 + 0.025 * (i % 2), roof = 0.1;
    const wall = shapeOf([[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]]);
    for (const x of [-w / 4, w / 4]) wall.holes.push(new THREE.Path([[x - 0.018, h * 0.4], [x + 0.018, h * 0.4], [x + 0.018, h * 0.8], [x - 0.018, h * 0.8]].map(p => new THREE.Vector2(...p))));
    const y = waves(-0.24, [0.13, 1.9, 3.1], [0.05, 0.7, 1])(a * 2.8) - 0.03;
    stand(cut(wall, ['#8a63b8', '#a86aa8', '#7560b8'][i % 3]), 2.74, a, y);
    stand(new THREE.Mesh(new THREE.PlaneGeometry(w * 0.9, h * 0.9), pane), 2.75, a, y + h / 2);
    stand(cut(shapeOf([[-w * 0.64, 0], [w * 0.64, 0], [w * 0.1, roof], [-w * 0.1, roof]]), ['#d9647e', '#c9567a', '#e0776e'][i % 3]), 2.73, a, y + h);
  });
  // A sea of clouds, and the book on it.
  sheet(1.85, '#6d6cc0', puffs(-0.82, 1.85, 0.16, 0.3), '#3a3f94');
  sheet(1.55, '#8f8ad6', puffs(-0.93, 1.55, 0.14, 0.26), '#5a58b4');
  const ground = shade(new THREE.Mesh(new THREE.CylinderGeometry(3.4, 3.4, 0.05, 72), paper('#4a4a9e')));
  ground.position.set(MIDDLE[0], -0.775, MIDDLE[1]);
  ground.name = 'ground';
  root.add(ground);
  kit.solid(ground, 'cylinder', { id: 'ground' });
  [[-1.75, 0.35, 0.9, 0.3, '#b9b2ec', -0.75], [-1.35, 0.85, 0.8, 0.24, '#d6cff6', -0.77], [0.9, 0.75, 0.9, 0.28, '#c6bff2', -0.76], [1.25, 0.2, 1, 0.34, '#a9a2e4', -0.75],
    [-0.35, 1.08, 1, 0.2, '#e4def9', -0.78], [0.35, 1.0, 0.8, 0.22, '#cfc8f4', -0.77], [-1.6, -0.35, 0.9, 0.36, '#9d97de', -0.75], [1.35, -0.5, 1, 0.4, '#9690da', -0.75]].forEach(([x, z, w, h, c, y], i) => {
    const puff = cut(cloud(w, h, 4 + i % 3), c, 0.012, 0.5);
    puff.position.set(x, y, z); puff.rotation.y = -0.5;
    world.add(puff);
  });

  // Stars on strings.
  const string = new THREE.LineBasicMaterial({ color: '#8d86c9', transparent: true, opacity: 0.55 });
  const swinging = [];
  [[2.3, -0.02, 0.62, 0.05], [2.1, 0.12, 0.8, 0.034], [1.9, 0.44, 0.74, 0.04], [2.2, 0.56, 0.6, 0.055], [2.0, 0.72, 0.78, 0.036], [2.3, 0.86, 0.66, 0.048], [2.1, 0.99, 0.8, 0.036],
    [2.2, -0.4, 0.7, 0.05], [2, -0.8, 0.8, 0.04], [2.3, -1.2, 0.65, 0.05], [2.1, 1.25, 0.7, 0.045]].forEach(([r, a, y, size], i) => {
    const hang = new THREE.Group();
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, y - 2.2, 0)]), string);
    const one = cut(star(size), ['#ffcf5c', '#ffe3a0', '#ffb45e'][i % 3], 0.01, 0.5);
    one.material = one.material.map(m => { const own = m.clone(); own.emissive = new THREE.Color('#ff9d2e'); own.emissiveIntensity = 0.28; return own; });
    one.position.y = y - 2.2 - size * 0.9;
    hang.add(line, one);
    hang.position.set(...spot(r, a, 2.2)); hang.rotation.y = -a;
    world.add(hang); swinging.push([hang, i, one]);
  });
  const tiny = [];
  for (let i = 0; i < 90; i++) tiny.push(...spot(3.3, between(FROM, TO), between(0.15, 2)));
  const glitter = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(tiny, 3)), new THREE.PointsMaterial({ color: '#cfd2ff', size: 0.016 }));
  world.add(glitter);
  kit.decor(world);
  root.add(world);

  // ---- The book ---------------------------------------------------------------------------------------------------
  const book = new THREE.Group();
  book.position.set(...LAMP);
  book.rotation.y = TURN;
  root.add(book);
  const block = (w, h, d, x, y, z, material, r = 0.012) => {
    const s = new THREE.Shape(), a = w / 2, b = d / 2;
    s.moveTo(-a + r, -b); s.lineTo(a - r, -b); s.quadraticCurveTo(a, -b, a, -b + r); s.lineTo(a, b - r); s.quadraticCurveTo(a, b, a - r, b);
    s.lineTo(-a + r, b); s.quadraticCurveTo(-a, b, -a, b - r); s.lineTo(-a, -b + r); s.quadraticCurveTo(-a, -b, -a + r, -b);
    const geometry = new THREE.ExtrudeGeometry(s, { depth: h, bevelEnabled: false, curveSegments: 6 });
    geometry.rotateX(-Math.PI / 2);
    const mesh = shade(new THREE.Mesh(geometry, material));
    mesh.position.set(x, y, z);
    book.add(mesh);
    return mesh;
  };
  const leaves = canvas(64, 64, (g, w, h) => { g.fillStyle = '#f0dfbf'; g.fillRect(0, 0, w, h); for (let y = 0; y < h; y += 4) { g.fillStyle = y % 8 ? 'rgba(150,110,80,.30)' : 'rgba(150,110,80,.14)'; g.fillRect(0, y, w, 1.4); } });
  leaves.wrapS = leaves.wrapT = THREE.RepeatWrapping; leaves.repeat.set(4, 14);
  const pageSide = new THREE.MeshStandardMaterial({ map: leaves, roughness: 0.95 });
  const PAGE = { from: -0.44, fold: 0.28, to: 1.0, near: 0.78, far: -0.58 };
  const wide = PAGE.to - PAGE.from, deep = PAGE.near - PAGE.far, midX = (PAGE.to + PAGE.from) / 2, midZ = (PAGE.near + PAGE.far) / 2;
  const pages = block(wide, 0.07, deep, midX, -0.07, midZ, [paper('#fbeed3'), pageSide]);
  pages.name = 'book'; kit.solid(pages, 'box', { id: 'book' });
  kit.decor(block(wide + 0.07, 0.022, deep + 0.07, midX, -0.092, midZ, [paper('#c23b52'), paper('#e0657a')], 0.03));
  // The books under it.
  for (const [w, h, d, y, x, turn, c, id] of [[1.34, 0.17, 1.22, -0.262, 0.02, 0.1, '#1f8f8a', 'book-2'], [1.42, 0.15, 1.3, -0.412, -0.02, -0.12, '#e39a35', 'book-3'], [1.26, 0.34, 1.16, -0.752, 0.03, 0.05, '#7a4fb5', 'book-4']]) {
    const inner = block(w - 0.05, h - 0.04, d - 0.05, midX + x, y + 0.02, midZ, [paper('#f4e4c4'), pageSide]);
    const lower = block(w, 0.02, d, midX + x, y, midZ, [paper(c), paper(lighter(c, 0.25))], 0.03);
    const upper = block(w, 0.02, d, midX + x, y + h - 0.02, midZ, [paper(c), paper(lighter(c, 0.25))], 0.03);
    const spine = block(0.03, h, d, midX + x - w / 2 + 0.01, y, midZ, [paper(c), paper(c)], 0.012);
    for (const part of [inner, lower, upper, spine]) { part.rotation.y = turn; kit.decor(part); }
    const about = new THREE.Vector3(-w / 2 + 0.01, 0, 0).applyAxisAngle(new THREE.Vector3(0, 1, 0), turn);
    spine.position.set(midX + x + about.x, y, midZ + about.z);
    inner.name = id; kit.solid(inner, 'box', { id });
  }

  // What is printed on the robot's page.
  const print = canvas(1024, 1820, (g, w, h) => {
    g.clearRect(0, 0, w, h);
    g.strokeStyle = '#c9565f'; g.lineWidth = 5; g.strokeRect(46, 46, w - 92, h - 92);
    g.strokeStyle = 'rgba(201,86,95,.45)'; g.lineWidth = 2; g.strokeRect(62, 62, w - 124, h - 124);
    g.fillStyle = '#c23b52'; g.font = 'bold 250px Georgia, serif'; g.fillText('O', 104, 1290);
    g.fillStyle = '#4a3550'; g.font = '66px Georgia, serif';
    ['nce upon a night,', 'a little dragon', 'could not find'].forEach((line, i) => g.fillText(line, 318, 1140 + i * 84));
    ['the way home. So a lamp', 'leaned down, and lit', 'the path with shadows.'].forEach((line, i) => g.fillText(line, 110, 1400 + i * 88));
    g.fillStyle = '#e39a35';
    for (const [x, y, r] of [[512, 1690, 26], [430, 1694, 14], [594, 1694, 14], [130, 140, 24], [w - 130, 140, 24]]) {
      g.beginPath();
      for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, q = i % 2 ? r * 0.45 : r; g.lineTo(x + Math.cos(a) * q, y + Math.sin(a) * q); }
      g.fill();
    }
  });
  const printed = new THREE.Mesh(new THREE.PlaneGeometry(PAGE.fold - PAGE.from, deep), new THREE.MeshStandardMaterial({ map: print, transparent: true, roughness: 0.95, polygonOffset: true, polygonOffsetFactor: -2 }));
  printed.rotation.x = -Math.PI / 2; printed.position.set((PAGE.from + PAGE.fold) / 2, 0.0008, midZ); printed.receiveShadow = true;
  book.add(printed); kit.decor(printed);

  // ---- The theatre that folds up out of it --------------------------------------------------------------------------
  /** Stand a card in the theatre so that it faces the robot: its own x runs along the book's z. */
  const facing = (mesh, far, side = 0, y = 0) => { mesh.rotation.y = -Math.PI / 2; mesh.position.set(far, y, side); book.add(mesh); kit.decor(mesh); return mesh; };
  const rounded = (x0, x1, y0, y1, r, path = new THREE.Shape()) => {
    path.moveTo(x0, y0); path.lineTo(x1, y0); path.lineTo(x1, y1 - r); path.absarc(x1 - r, y1 - r, r, 0, Math.PI / 2, false);
    path.lineTo(x0 + r, y1); path.absarc(x0 + r, y1 - r, r, Math.PI / 2, Math.PI, false); path.lineTo(x0, y0);
    return path;
  };
  const screen = shade(new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.7, 0.98), paper('#fff0d2', { emissive: '#4a3a80', emissiveIntensity: 0.05 })));
  screen.position.set(SCREEN + 0.01, 0.35, 0.2); screen.name = 'screen';
  book.add(screen); kit.solid(screen, 'box', { id: 'screen' });
  const trim = rounded(-0.31, 0.71, 0, 0.74, 0.2); trim.holes.push(rounded(-0.215, 0.615, 0.035, 0.655, 0.15, new THREE.Path()));
  facing(cut(trim, '#f0a24a', 0.008, 0.5), SCREEN - 0.004);
  const leafy = new THREE.Shape();
  leafy.moveTo(-0.4, 0); leafy.lineTo(0.8, 0);
  const crown = [];
  for (let i = 0; i <= 15; i++) { const k = i / 15, a = Math.PI * k; crown.push([0.2 + 0.615 * Math.sign(Math.cos(a)) * Math.abs(Math.cos(a)) ** 0.62, 0.12 + 0.74 * Math.sin(a) ** 0.55]); }
  crown.forEach(([x, y], i) => {
    if (!i) return leafy.lineTo(x, y);
    const [px, py] = crown[i - 1], mx = (x + px) / 2, my = (y + py) / 2, dx = mx - 0.2, dy = my - 0.35, l = Math.hypot(dx, dy);
    leafy.quadraticCurveTo(mx + dx / l * 0.07, my + dy / l * 0.07, x, y);
  });
  leafy.lineTo(-0.4, 0);
  // Its back, for whoever walks round it: the same crown with a moon and stars.
  facing(cut(leafy.clone(), '#23306f', 0.008, 0.45), SCREEN + 0.03);
  const behind = (shape, side, y, color) => { const m = cut(shape, color, 0.006, 0.4); m.rotation.y = Math.PI / 2; m.position.set(SCREEN + 0.031, y, side); book.add(m); kit.decor(m); };
  const crescent = new THREE.Shape(); crescent.absarc(0, 0, 0.13, 0.9, 5.4, false); crescent.quadraticCurveTo(-0.045, -0.01, 0.13 * Math.cos(0.9), 0.13 * Math.sin(0.9));
  behind(crescent, 0.2, 0.46, '#ffd98c');
  for (const [side, y, r] of [[-0.12, 0.62, 0.035], [0.52, 0.6, 0.045], [0.02, 0.24, 0.03], [0.42, 0.27, 0.035], [0.62, 0.36, 0.025], [-0.2, 0.38, 0.028]]) behind(star(r), side, y, '#ffe9b4');
  leafy.holes.push(rounded(-0.245, 0.645, 0.02, 0.685, 0.17, new THREE.Path()));
  facing(cut(leafy, '#1c7f83', 0.009, 0.45), SCREEN - 0.024);
  // Trees and bushes on both sides of the picture, each a sheet nearer.
  for (const [side, w, h, far, c, tiers] of [[-0.36, 0.3, 0.66, 0.045, '#15606e', 5], [0.79, 0.32, 0.74, 0.045, '#15606e', 5], [-0.45, 0.24, 0.44, 0.075, '#2a9a86', 4], [0.86, 0.26, 0.5, 0.075, '#2a9a86', 4], [0.72, 0.18, 0.3, 0.1, '#5cc08f', 4], [-0.33, 0.16, 0.25, 0.1, '#5cc08f', 4]])
    facing(cut(pine(w, h, tiers), c, 0.008, 0.45), SCREEN - far, side);
  const bush = (from, to, tall, n) => { const s = new THREE.Shape(); s.moveTo(from, 0); for (let i = 0; i < n; i++) { const w = (to - from) / n; s.absellipse(from + w * (i + 0.5), tall * 0.45, w * 0.55, tall * (0.4 + 0.18 * ((i * 7) % 4) / 3), Math.PI, 0, true, 0); } s.lineTo(to, 0); return s; };
  facing(cut(bush(-0.42, 0.88, 0.05, 15), '#1b6f74', 0.008, 0.45), SCREEN - 0.06);
  // The title on a ribbon.
  const ribbon = canvas(1024, 200, (g, w, h) => { g.fillStyle = '#d8475c'; g.fillRect(0, 0, w, h); g.strokeStyle = 'rgba(255,226,170,.8)'; g.lineWidth = 5; g.strokeRect(-20, 16, w + 40, h - 32); g.fillStyle = '#fff0cf'; g.font = 'bold 116px Georgia, serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('Shadow Story', w / 2, h / 2 + 6); });
  for (const s of [-1, 1]) facing(cut(shapeOf([[0, 0], [s * 0.13, 0], [s * 0.095, 0.045], [s * 0.13, 0.09], [0, 0.09]]), '#a92c47', 0.006, 0.35), SCREEN - 0.05, 0.2 + s * 0.2, 0.765);
  const title = shade(new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.098, 0.008), paper('#e8788a')));
  const words = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 0.098), new THREE.MeshStandardMaterial({ map: ribbon, roughness: 0.9, emissive: '#ffffff', emissiveMap: ribbon, emissiveIntensity: 0.12 }));
  words.position.z = 0.0045; title.add(words);
  facing(title, SCREEN - 0.066, 0.2, 0.83);

  // The stage: a folded box behind three little hills.
  const stage = shade(new THREE.Mesh(new THREE.BoxGeometry(0.1, STAGE, 0.46), paper('#25825f')));
  stage.position.set(0.28, STAGE / 2, 0.1); stage.name = 'stage';
  book.add(stage); kit.solid(stage, 'box', { id: 'stage' });
  const grass = (from, to, low, high, n) => {
    const s = new THREE.Shape(); s.moveTo(from, 0);
    for (let i = 0; i < n; i++) { const w = (to - from) / n, k = (i + 0.5) / n; s.absellipse(from + w * (i + 0.5), low + (high - low) * k - 0.02, w * 0.54, 0.02 + 0.012 * ((i * 5) % 3), Math.PI, 0, true, 0); }
    s.lineTo(to, 0); return s;
  };
  const petals = ['#ffd56b', '#ff9aa2', '#fff0d6'];
  const flower = (x, y, r, c) => { const g = new THREE.Group(); const f = cut(star(r, 0.62), petals[c], 0.004, 0.5); const m = new THREE.Mesh(new THREE.CircleGeometry(r * 0.32, 14), paper('#e8743b')); m.position.z = 0.0045; g.add(f, m); g.position.set(x, y, 0.007); return g; };
  [[0.225, -0.14, 0.34, 0.215, 0.215, 11, '#2f9a72', [[-0.09, 0.17, 0], [0.13, 0.185, 1], [0.29, 0.17, 2]]],
    [0.205, -0.17, 0.38, 0.17, 0.12, 9, '#1f7f6c', [[0.02, 0.115, 2], [0.22, 0.095, 0]]],
    [0.185, -0.2, 0.42, 0.06, 0.1, 8, '#155f63', [[-0.1, 0.035, 1], [0.33, 0.055, 2]]]].forEach(([far, from, to, low, high, n, c, buds]) => {
    const card = cut(grass(from, to, low, high, n), c, 0.007, 0.35);
    for (const [x, y, k] of buds) card.add(flower(x, y, 0.014, k));
    facing(card, far);
  });
  // The end of the stage that the picture sees: the same grass folded round the corner.
  for (const [z, high, w, c] of [[0.342, 0.19, 0.15, '#1f7f6c'], [0.362, 0.1, 0.22, '#155f63']]) {
    const card = cut(grass(-w / 2, w / 2, high, high * 0.8, 4), c, 0.007, 0.35);
    card.add(flower(0.02, high * 0.55, 0.013, z > 0.35 ? 0 : 1));
    card.position.set(0.29, 0, z); book.add(card); kit.decor(card);
  }
  // Toadstools and flowers on the page.
  const flat = (mesh, x, z, turn = -0.65) => { mesh.position.set(x, 0, z); mesh.rotation.y = turn; book.add(mesh); kit.decor(mesh); };
  for (const [x, z, s] of [[0.36, 0.5, 1], [0.42, 0.56, 0.7], [0.2, 0.47, 0.6]]) {
    const stool = new THREE.Group();
    const stem = cut(shapeOf([[-0.012, 0], [0.012, 0], [0.009, 0.05], [-0.009, 0.05]]), '#ffe9cc', 0.006);
    const cap = cut(new THREE.Shape().absellipse(0, 0, 0.042, 0.038, 0, Math.PI, false, 0), '#e8505b', 0.012);
    cap.position.set(0, 0.044, -0.003); stool.add(stem, cap);
    for (const [dx, dy, r] of [[-0.018, 0.012, 0.0065], [0.004, 0.022, 0.0075], [0.022, 0.01, 0.0055]]) { const dot = new THREE.Mesh(new THREE.CircleGeometry(r, 16), paper('#fff3df')); dot.position.set(dx, 0.044 + dy, 0.0095); stool.add(dot); }
    stool.scale.setScalar(s); flat(stool, x, z);
  }

  // The figures: flat cards, cut from the outlines at the end of this file.
  const ring = (text) => text.split(' ').map(p => new THREE.Vector2(...p.split(',').map(n => Number(n) * 1e-4 * SCALE)));
  const cast = {};
  let showing = 'home';
  for (const [name, [outline, ...holes]] of Object.entries(FIGURES)) {
    const shape = new THREE.Shape(ring(outline));
    for (const hole of holes) shape.holes.push(new THREE.Path(ring(hole)));
    const body = cut(shape, COLOURS[name], 0.004, 0.6);
    body.name = 'figure-' + name;
    body.visible = false;
    facing(body, FRONT);
    cast[name] = { body, up: 0, size: 1, wanted: false };
  }
  function place(scene) {
    const spots = SCENES[scene];
    if (!spots) return;
    showing = scene;
    for (const [name, one] of Object.entries(cast)) {
      one.wanted = name in spots;
      if (!one.wanted) continue;
      const [far, side, raised = 0, size = 1] = spots[name];
      one.size = size;
      one.body.position.set(far, STAGE + raised, side);
    }
  }
  place('home');
  for (const one of Object.values(cast)) { one.up = one.wanted ? 1 : 0; one.body.visible = one.wanted; }

  // ---- Leo --------------------------------------------------------------------------------------------------------
  const leo = new THREE.Group();
  leo.position.set(LEO[0], LEO[1], LEO[2]);
  leo.rotation.y = LEO[3];
  const ball = (parent, color, x, y, z, w, h = w, d = w, more) => {
    const m = shade(new THREE.Mesh(new THREE.SphereGeometry(1, 36, 24), paper(color, more)));
    m.position.set(x, y, z); m.scale.set(w, h, d); parent.add(m); return m;
  };
  const limb = (parent, color, from, to, r) => {
    const a = new THREE.Vector3(...from), b = new THREE.Vector3(...to), way = b.clone().sub(a);
    const m = shade(new THREE.Mesh(new THREE.CapsuleGeometry(r, way.length(), 8, 20), paper(color)));
    m.position.copy(a).addScaledVector(way, 0.5); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), way.normalize()); parent.add(m); return m;
  };
  const SKIN = '#f6bd92', SUIT = '#ee6f57', CUFF = '#fff0d6', HAIR = '#4a2a22';
  // His seat: a heap of cloud.
  for (const [x, y, z, r] of [[0, -0.12, 0, 0.21], [-0.2, -0.17, 0.02, 0.15], [0.2, -0.17, 0.0, 0.16], [0.02, -0.18, -0.17, 0.17], [-0.1, -0.2, 0.17, 0.14], [0.13, -0.2, 0.16, 0.13], [-0.3, -0.27, -0.03, 0.12], [0.31, -0.27, 0.02, 0.12]]) ball(leo, '#d9d4fb', x, y, z, r, r * 0.72, r);
  const drops = canvas(256, 256, (g, w, h) => {
    g.fillStyle = SUIT; g.fillRect(0, 0, w, h); g.fillStyle = '#ffeec2';
    for (const [x, y, r] of [[50, 60, 20], [180, 40, 13], [120, 140, 18], [220, 170, 20], [40, 200, 13], [150, 230, 12]]) { g.beginPath(); for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, q = i % 2 ? r * 0.45 : r; g.lineTo(x + Math.cos(a) * q, y + Math.sin(a) * q); } g.fill(); }
  });
  drops.wrapS = drops.wrapT = THREE.RepeatWrapping; drops.repeat.set(3, 1.4);
  const pyjama = new THREE.MeshStandardMaterial({ map: drops, bumpMap: grain, bumpScale: 0.6, roughness: 0.95 });
  const trunk = new THREE.Group(); leo.add(trunk);
  const profile = [[0.001, 0], [0.085, 0.004], [0.104, 0.035], [0.102, 0.075], [0.088, 0.125], [0.068, 0.165], [0.046, 0.188], [0.001, 0.196]].map(p => new THREE.Vector2(...p));
  const torso = shade(new THREE.Mesh(new THREE.LatheGeometry(new THREE.SplineCurve(profile).getPoints(30), 40), pyjama));
  torso.scale.z = 0.86; trunk.add(torso);
  for (const y of [0.075, 0.11, 0.145]) ball(trunk, CUFF, 0, y, 0.087 - (y - 0.075) * 0.24, 0.0075, 0.0075, 0.005);
  for (const s of [-1, 1]) {
    limb(leo, SUIT, [s * 0.06, 0.035, 0.02], [s * 0.145, 0.04, 0.12], 0.042).material = pyjama;
    limb(leo, SUIT, [s * 0.145, 0.035, 0.125], [s * 0.035, 0.03, 0.18], 0.036).material = pyjama;
    ball(leo, SKIN, -s * 0.012, 0.028, 0.2, 0.034, 0.026, 0.028);
  }
  const arms = [-1, 1].map(s => {
    const arm = new THREE.Group(); arm.position.set(s * 0.072, 0.158, 0.012); trunk.add(arm);
    limb(arm, SUIT, [0, 0, 0], [s * 0.04, -0.07, 0.035], 0.027).material = pyjama;
    limb(arm, SUIT, [s * 0.04, -0.07, 0.035], [-s * 0.012, -0.085, 0.1], 0.024).material = pyjama;
    ball(arm, CUFF, -s * 0.013, -0.085, 0.1, 0.027, 0.027, 0.012);
    ball(arm, SKIN, -s * 0.02, -0.085, 0.118, 0.022);
    return arm;
  });
  const head = new THREE.Group(); head.position.set(0, 0.185, 0.008); trunk.add(head);
  ball(head, SKIN, 0, 0.105, 0, 0.118, 0.11, 0.108);
  for (const s of [-1, 1]) { ball(head, SKIN, s * 0.115, 0.095, -0.004, 0.023, 0.028, 0.016); ball(head, '#f28c7c', s * 0.066, 0.073, 0.082, 0.021, 0.014, 0.01); }
  ball(head, '#f0a985', 0, 0.088, 0.108, 0.012, 0.01, 0.01);
  const eyes = [-1, 1].map(s => {
    const eye = new THREE.Group(); eye.position.set(s * 0.042, 0.108, 0.097); eye.rotation.y = s * 0.36; head.add(eye);
    ball(eye, '#251a24', 0, 0, 0, 0.0135, 0.019, 0.006, { roughness: 0.35 });
    const glint = new THREE.Mesh(new THREE.CircleGeometry(0.0042, 12), new THREE.MeshBasicMaterial({ color: '#ffffff' })); glint.position.set(0.004, 0.007, 0.0068); eye.add(glint);
    const brow = limb(head, HAIR, [s * 0.03, 0.143, 0.1], [s * 0.056, 0.144, 0.09], 0.0032); brow.castShadow = false;
    return eye;
  });
  const mouth = ball(head, '#8e2f3a', 0, 0.058, 0.0975, 0.016, 0.006, 0.006);
  // Hair under a nightcap that flops to one side.
  const hair = shade(new THREE.Mesh(new THREE.SphereGeometry(1, 40, 24, 0, Math.PI * 2, 0, Math.PI * 0.56), paper(HAIR)));
  hair.scale.set(0.126, 0.12, 0.117); hair.position.set(0, 0.108, -0.008); hair.rotation.x = -0.42; head.add(hair);
  for (const [x, y, r] of [[-0.066, 0.158, 0.03], [-0.03, 0.168, 0.032], [0.012, 0.167, 0.033], [0.052, 0.162, 0.031]]) ball(head, HAIR, x, y, 0.082 - Math.abs(x) * 0.28, r, r * 0.62, r * 0.5).rotation.z = -x * 5;
  const stripes = canvas(8, 256, (g, w, h) => { for (let i = 0; i < 8; i++) { g.fillStyle = i % 2 ? '#fff0d0' : '#2fa39a'; g.fillRect(0, i * h / 8, w, h / 8); } });
  const nightcap = new THREE.MeshStandardMaterial({ map: stripes, bumpMap: grain, bumpScale: 0.6, roughness: 0.95 });
  const cone = new THREE.CylinderGeometry(0.012, 0.117, 0.24, 40, 16); cone.translate(0, 0.12, 0);
  const p = cone.getAttribute('position');
  for (let i = 0; i < p.count; i++) {
    const k = p.getY(i) / 0.24, bend = k * k;
    p.setXYZ(i, p.getX(i) - 0.15 * bend, p.getY(i) * (1 - 0.62 * bend), p.getZ(i) * 0.95 - 0.045 * bend);
  }
  cone.computeVertexNormals();
  const cap = new THREE.Group(); cap.position.set(0, 0.158, -0.012); cap.rotation.x = -0.2; head.add(cap);
  cap.add(shade(new THREE.Mesh(cone, nightcap)));
  const band = shade(new THREE.Mesh(new THREE.TorusGeometry(0.112, 0.019, 14, 44), paper(CUFF))); band.rotation.x = Math.PI / 2; band.scale.y = 0.95; cap.add(band);
  const tip = cut(star(0.042, 0.55), '#ffe9a8', 0.014, 0.4); tip.position.set(-0.165, 0.075, -0.045); tip.rotation.z = 0.3; cap.add(tip);
  // His bear, in his arms.
  const bear = new THREE.Group(); bear.position.set(0, 0.065, 0.128); bear.scale.setScalar(0.62); trunk.add(bear);
  for (const [x, y, z, r, c] of [[0, 0, 0, 0.055, '#b9793f'], [0, 0, 0.02, 0.041, '#efca94'], [0, 0.083, 0, 0.046, '#b9793f'], [0, 0.072, 0.034, 0.021, '#efca94'], [-0.036, 0.12, 0, 0.019, '#b9793f'], [0.036, 0.12, 0, 0.019, '#b9793f'],
    [-0.036, -0.035, 0.045, 0.024, '#b9793f'], [0.036, -0.035, 0.045, 0.024, '#b9793f'], [0, 0.079, 0.053, 0.0065, '#251a24'], [-0.017, 0.096, 0.04, 0.0055, '#251a24'], [0.017, 0.096, 0.04, 0.0055, '#251a24']]) ball(bear, c, x, y, z, r);
  kit.decor(leo);
  root.add(leo);

  // ---- Light ------------------------------------------------------------------------------------------------------
  root.add(new THREE.HemisphereLight('#7f86ff', '#5a2f7a', 0.38));
  // A warm glow on the paper hills and on Leo. It comes from behind the screen, so it leaves the shadows alone.
  const glow = new THREE.PointLight('#ff9d6e', 0.9, 3.2, 1.6);
  glow.position.set(...spot(2.6, MOON[0], 0.2)); root.add(glow);

  // The night light by Leo's side: a warm little lantern of paper, for his face and for the page.
  const lantern = new THREE.Group();
  const shadeOf = new THREE.Mesh(new THREE.SphereGeometry(0.05, 24, 16), paper('#ffd08a', { emissive: '#ff9a3c', emissiveIntensity: 1.1 }));
  shadeOf.scale.y = 0.85; shadeOf.position.y = 0.05;
  const lid = shade(new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.026, 0.01, 20), paper('#c23b52'))), base = lid.clone();
  lid.position.y = 0.093; base.position.y = 0.006;
  lantern.add(shadeOf, lid, base); lantern.position.set(-0.335, 0, -0.17); book.add(lantern); kit.decor(lantern);
  const candle = new THREE.PointLight('#ffb068', 0.42, 1.1, 1.5);
  candle.position.set(-0.24, 0.24, -0.27); book.add(candle);

  const down = new THREE.Vector3(0, -1, 0), from = new THREE.Vector3(), way = new THREE.Vector3();
  let bulb;

  // Fireflies.
  const soft = canvas(64, 64, (g) => { const f = g.createRadialGradient(32, 32, 0, 32, 32, 32); f.addColorStop(0, 'rgba(255,255,255,1)'); f.addColorStop(0.25, 'rgba(255,236,170,.75)'); f.addColorStop(1, 'rgba(255,190,80,0)'); g.fillStyle = f; g.fillRect(0, 0, 64, 64); });
  const homes = Array.from({ length: 34 }, () => { const [x, y, z] = spot(between(0.75, 1.9), between(-1.6, 1.5), between(-0.45, 0.62)); return [x, y, z, random() * 7, between(0.3, 0.8)]; });
  const sparks = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(homes.flatMap(h => h.slice(0, 3)), 3)),
    new THREE.PointsMaterial({ map: soft, size: 0.045, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, color: '#ffd27a' }));
  sparks.frustumCulled = false; root.add(sparks); kit.decor(sparks);

  // Dust in the robot's light, between its head and the screen: a cone of specks, its tip at the lamp.
  const specks = Array.from({ length: 70 }, () => { const y = Math.sqrt(random()), a = random() * 7, q = Math.sqrt(random()) * y; return [q * Math.cos(a), -y, q * Math.sin(a), random() * 7]; });
  const dust = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(specks.flatMap(d => d.slice(0, 3)), 3)),
    new THREE.PointsMaterial({ map: soft, size: 0.006, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  dust.frustumCulled = false; dust.visible = false; root.add(dust); kit.decor(dust);

  let page;
  let blink = 3, talk = 0, clock = 0;
  return kit.finish({
    sky: '#0c1242',
    exposure: 1.15,
    sun: { color: '#b9b4ff', intensity: 5, position: [2.6, 2.6, 2.3], target: [-0.35, -0.2, -0.9], angle: 0.62, penumbra: 0.6 },
    view: { back: 1.62, up: 0.15, overview: { x: -0.24, z: -0.18, azimuth: -AHEAD, down: 1.27 } },
    topics: ['stage/scene'],
    onTopic(topic, message) { if (topic === 'stage/scene') place(message.scene); },
    update(t, dt) {
      const scene = root.parent;
      if (scene) {
        // Night: the viewer's daylight would wash the shadows out. Leo is drawn here, in paper, so its own person stays hidden.
        scene.environmentIntensity = 0.05;
        const person = scene.getObjectByName('person-leo');
        if (person) person.visible = false;
      }
      clock += dt;
      // The dust follows the robot's own light: its place, way, colour and level.
      if (scene && !bulb?.parent) { bulb = undefined; scene.traverse(o => { if (o.isSpotLight && o.parent?.parent?.name === 'wrist_roll') bulb = o; }); }
      dust.visible = !!bulb && bulb.intensity > 0.01;
      if (dust.visible) {
        bulb.getWorldPosition(from); bulb.target.getWorldPosition(way).sub(from).normalize();
        dust.quaternion.setFromUnitVectors(down, way);
        dust.position.copy(from);
        dust.scale.set(0.27, 0.5, 0.27);
        dust.material.color.copy(bulb.color);
        dust.material.opacity = Math.min(0.8, 0.6 * bulb.intensity);
        const place = dust.geometry.getAttribute('position');
        specks.forEach(([x, y, z, k], i) => place.setXYZ(i, x + 0.05 * Math.sin(t * 0.3 + k), y + 0.03 * Math.sin(t * 0.23 + k * 2), z + 0.05 * Math.cos(t * 0.27 + k)));
        place.needsUpdate = true;
      }
      // A new figure folds up from the stage, an old one folds away.
      for (const one of Object.values(cast)) {
        const goal = one.wanted ? 1 : 0;
        one.up += Math.sign(goal - one.up) * Math.min(Math.abs(goal - one.up), dt * 3);
        one.body.scale.set(one.size, one.size, 1);
        one.body.rotation.set(0, -Math.PI / 2, 0);
        one.body.rotateX((1 - one.up) ** 2 * Math.PI / 2);
        one.body.visible = one.up > 0.01;
      }
      for (const [hang, i, one] of swinging) { hang.rotation.z = 0.02 * Math.sin(t * 0.7 + i); one.rotation.y = 0.5 * Math.sin(t * 0.5 + i * 2); }
      const at = sparks.geometry.getAttribute('position');
      homes.forEach(([x, y, z, k, v], i) => at.setXYZ(i, x + 0.09 * Math.sin(t * v + k), y + 0.06 * Math.sin(t * v * 1.4 + k * 2), z + 0.09 * Math.cos(t * v * 0.8 + k)));
      at.needsUpdate = true;
      sparks.material.opacity = 0.75 + 0.25 * Math.sin(t * 2.1);
      page ??= document.querySelector('canvas[data-people]');
      // Leo breathes, blinks, talks, and does what the scene says he does.
      const doing = /leo@[^:]*:(\w+)/.exec(page?.dataset.people ?? '')?.[1] ?? 'sit';
      const ease = (now, to, speed = 6) => now + (to - now) * Math.min(1, dt * speed);
      trunk.rotation.x = ease(trunk.rotation.x, showing === 'wolf' ? -0.13 : 0, 4);
      torso.scale.y = 1 + 0.012 * Math.sin(t * 1.9);
      talk = ease(talk, doing === 'talk' ? 1 : 0, 10);
      mouth.scale.y = 0.0055 + talk * 0.011 * Math.abs(Math.sin(clock * 9));
      const sleepy = doing === 'lean';
      blink -= dt; if (blink < -0.14) blink = 2.4 + 2 * Math.abs(Math.sin(clock));
      const scared = showing === 'wolf' ? 1 : 0;
      const open = blink < 0 && !scared ? 0.1 : sleepy ? 0.3 : 1 + 0.25 * scared;
      for (const eye of eyes) eye.scale.y = ease(eye.scale.y, open, 22);
      head.rotation.x = ease(head.rotation.x, sleepy ? 0.3 : 0.02 + 0.03 * Math.sin(t * 0.8) - talk * 0.05, 3);
      head.rotation.z = ease(head.rotation.z, sleepy ? 0.3 : 0.06 * Math.sin(t * 0.45), 3);
      arms[1].rotation.x = ease(arms[1].rotation.x, doing === 'wave' ? -2.1 : 0, 6);
      arms[1].rotation.z = doing === 'wave' ? 0.3 + 0.35 * Math.sin(clock * 9) : ease(arms[1].rotation.z, 0, 6);
    },
  });
}

// Outlines of the six figures, in tenths of a millimetre: the silhouette first, then its holes.
const FIGURES = {
  house: [
    '237,0 -237,0 -237,34 -257,36 -265,42 -269,49 -268,66 -260,78 -234,92 -227,98 -225,110 -240,203 -244,208 -266,212 -280,230 -280,272 -274,278 -260,282 -253,287 -265,370 -269,379 -275,379 -299,363 -309,365 -313,371 -309,388 -310,393 -317,398 -336,401 -339,414 -270,498 -230,552 -110,725 -58,805 -50,813 -36,812 40,742 53,740 58,747 59,776 47,804 47,817 50,825 61,830 131,830 143,825 149,820 153,809 153,796 138,767 129,706 131,692 134,687 143,683 172,683 180,680 187,675 193,667 199,652 204,627 203,566 205,546 234,503 331,387 339,374 339,365 331,357 315,356 252,360 246,351 208,155 199,123 198,104 205,95 230,84 243,73 247,64 247,49 237,38',
    '-75,582 -53,601 -40,606 -16,609 -3,606 17,596 31,579 40,556 40,531 36,517 27,502 10,486 -12,478 -37,480 -59,490 -78,509 -85,531 -85,557',
    '4,276 -5,299 -21,313 -27,312 -54,286 -59,268 -57,265 -3,265 3,268',
  ],
  dragon: [
    '-209,0 209,0 209,38 121,38 177,53 188,66 190,81 184,90 177,94 162,96 144,94 140,98 140,107 147,139 145,161 138,180 118,206 117,212 123,220 127,220 150,207 187,200 201,184 211,186 219,193 233,193 240,203 240,232 233,243 222,247 206,246 199,249 176,271 151,288 162,345 168,353 214,356 242,365 256,364 270,372 285,388 293,407 298,442 296,462 287,470 271,468 257,476 252,509 245,531 234,550 214,568 182,584 144,590 128,605 110,615 86,621 68,630 62,630 55,623 55,610 63,594 79,579 65,567 60,566 27,578 6,590 -4,589 -10,579 -9,565 0,545 27,520 24,513 7,507 0,497 2,483 24,456 24,445 16,430 15,418 26,408 45,401 52,396 57,387 53,380 28,366 23,366 1,381 -17,401 -28,422 -33,447 -33,463 -27,497 -31,508 -42,518 -54,521 -61,512 -116,521 -167,518 -195,511 -205,504 -202,496 -179,488 -167,477 -164,465 -167,436 -146,429 -132,419 -126,408 -122,384 -118,378 -102,381 -84,379 -73,372 -63,357 -38,355 -32,348 -73,321 -97,323 -108,319 -114,308 -116,286 -120,281 -127,275 -155,279 -163,274 -170,255 -176,251 -188,251 -195,262 -203,268 -215,267 -227,260 -235,261 -241,269 -237,292 -241,298 -254,304 -256,308 -254,324 -247,343 -237,356 -219,365 -201,362 -194,352 -195,341 -200,335 -215,332 -216,325 -212,319 -204,316 -193,316 -183,319 -175,327 -167,345 -168,360 -175,375 -185,386 -210,395 -228,394 -249,386 -265,375 -276,363 -289,342 -298,306 -298,286 -294,267 -281,237 -257,209 -229,190 -195,178 -173,175 -117,177 -117,159 -140,133 -158,121 -162,111 -162,93 -150,52 -139,42 -125,41 -124,38 -209,38',
    '92,38 82,51 77,74 62,90 54,104 49,129 16,151 -2,123 -22,106 -45,95 -82,90 -86,85 -86,80 -73,60 -72,51 -75,42 -81,38',
  ],
  tree: [
    '-197,0 197,0 197,38 86,38 86,42 60,77 49,100 52,104 80,67 105,67 127,63 147,57 177,42 206,41 206,47 185,88 170,110 150,125 110,137 92,152 85,164 79,188 79,215 87,271 82,271 64,245 55,227 50,226 57,244 68,264 113,319 122,338 126,354 126,383 119,409 108,433 86,460 80,460 79,442 70,412 57,385 43,365 5,325 -36,293 -70,261 -145,165 -163,148 -166,149 -139,184 -94,250 -62,289 -5,349 0,350 -5,341 -5,337 0,337 39,380 57,408 66,434 71,455 74,487 78,494 102,519 126,558 144,573 158,578 167,578 199,567 211,567 225,573 225,582 206,578 188,582 181,588 203,601 203,606 188,606 193,625 197,628 211,626 235,627 247,633 255,641 277,644 282,651 282,660 277,667 277,679 268,687 251,689 241,684 235,684 225,690 213,690 203,685 192,697 182,701 166,701 151,696 143,689 138,670 129,668 119,659 118,647 122,639 137,632 154,631 170,637 182,633 183,625 175,605 151,591 134,588 132,596 142,615 142,620 132,617 118,604 113,612 116,628 113,631 101,630 98,622 108,600 110,593 107,588 74,564 66,562 54,563 36,520 20,499 18,504 36,537 55,591 58,630 52,658 52,676 64,699 80,715 108,713 119,716 133,724 147,739 156,744 174,745 193,739 218,739 230,743 245,754 250,772 243,788 231,799 215,806 180,802 163,820 145,824 140,828 142,836 155,854 155,868 147,884 134,897 101,909 74,910 53,905 22,891 15,891 10,897 6,912 -5,921 -31,930 -59,930 -84,924 -98,916 -126,892 -158,893 -186,883 -206,866 -213,844 -213,833 -209,824 -193,807 -199,781 -197,774 -190,766 -176,760 -160,758 -123,763 -122,743 -116,723 -89,685 -90,663 -106,622 -111,617 -116,619 -140,639 -167,649 -176,658 -179,667 -169,685 -169,694 -176,696 -182,687 -185,689 -190,716 -202,729 -208,729 -208,724 -199,707 -201,660 -225,665 -235,671 -227,683 -227,691 -235,699 -254,699 -262,692 -276,690 -282,683 -282,674 -277,669 -260,667 -250,669 -239,654 -222,646 -235,632 -251,632 -266,639 -272,639 -272,635 -267,630 -254,622 -223,623 -198,607 -170,599 -149,573 -122,559 -116,553 -107,483 -91,440 -86,440 -74,486 -68,498 -64,499 -81,428 -81,375 -73,377 -48,404 -43,404 -55,386 -115,321 -134,290 -151,248 -174,173 -188,138 -201,126 -228,114 -241,101 -278,48 -278,44 -262,42 -251,45 -215,58 -197,69 -196,67 -213,40 -213,34 -197,34',
    '-43,174 -62,90 -62,82 -58,73 -47,64 18,38 -168,38 -158,41 -112,66 -85,73 -76,83 -63,140 -53,167 -44,180',
    '25,683 42,706 48,722 48,739 37,747 26,745 23,733',
    '-39,588 -39,545 -43,543 -49,579 -47,604 -39,628 -30,649 -10,676 -9,674 -23,644 -36,609',
    '-105,764 -101,776 -95,782 -80,787 -86,734 -90,733 -100,743',
    '-94,562 -89,630 -92,630 -101,600 -102,567 -96,531 -89,516 -87,525',
    '-209,644 -198,644 -186,637 -175,622 -175,615 -190,616 -214,628 -217,635',
    '28,165 31,201 37,225 34,225 26,210 18,179 21,154 30,143 32,147',
  ],
  bridge: [
    '-420,0 420,0 420,32 438,30 598,32 600,36 600,60 596,69 509,76 460,117 459,150 463,154 460,176 465,181 465,195 459,201 461,230 458,243 461,248 461,266 458,269 458,287 454,291 411,291 407,286 407,267 403,257 391,261 385,272 368,271 346,283 321,288 301,299 275,307 267,318 246,322 192,343 189,348 194,354 194,369 189,373 190,395 180,403 147,403 141,400 141,374 134,370 134,353 137,347 112,347 107,354 93,354 80,352 73,345 -36,347 -91,345 -95,352 -111,353 -111,370 -115,373 -115,396 -118,401 -124,403 -158,403 -165,398 -165,374 -171,370 -171,353 -165,347 -165,344 -170,341 -234,318 -245,317 -273,304 -316,289 -340,289 -343,284 -352,284 -359,277 -387,270 -416,259 -421,267 -421,288 -425,291 -431,294 -468,291 -472,287 -472,268 -475,265 -470,224 -472,171 -475,165 -475,139 -472,135 -473,81 -489,76 -594,70 -599,67 -599,34 -591,31 -444,30 -420,32',
    '-99,137 -8,146 31,145 45,137 75,141 145,128 210,105 260,79 305,48 314,38 -306,38 -298,47 -256,76 -235,86 -216,99 -177,116',
    '-221,237 -210,217 -210,201 -203,195 -199,185 -199,175 -193,171 -245,154 -248,162 -256,164 -266,177 -240,230',
    '239,237 257,232 261,228 272,172 270,166 264,158 248,156 217,169 222,175 221,190 228,201 229,214',
    '69,227 70,265 67,274 61,274 28,218 18,205 16,198 66,201 64,220',
    '-400,172 -371,145 -370,136 -358,118 -353,117 -333,126 -341,133 -342,147 -361,188 -393,177',
    '343,121 353,133 355,141 363,144 391,172 388,181 370,190 359,186 333,141 332,126',
    '35,276 37,274 13,233 1,221 -28,274',
    '-41,303 51,302 63,317 61,319 28,321 -46,319',
    '-339,193 -313,207 -309,205 -292,177 -299,160 -311,145 -321,151',
    '-56,215 -51,203 -45,195 -22,196 -15,207 -49,268 -55,252 -53,231 -56,226',
    '-242,283 -254,256 -299,240 -304,241 -311,253 -309,262 -301,267 -269,274 -245,284',
    '-365,245 -419,227 -421,223 -421,199 -399,203 -392,209 -373,213 -364,240',
    '139,269 103,270 133,199 134,208 140,213 141,266',
    '-197,238 -181,198 -174,191 -172,199 -166,201 -166,232 -163,247 -168,256 -197,246',
    '-419,100 -415,98 -382,108 -381,113 -384,118 -397,127 -397,137 -411,152 -417,154 -417,141 -421,135 -418,122',
    '369,112 406,100 410,136 406,144 406,154 380,131 380,124 370,117',
    '293,153 286,145 288,142 308,136 309,153 318,160 340,198 339,201 328,204 302,167 301,154',
    '-116,228 -112,253 -115,268 -113,270 -75,271 -80,256 -113,220',
    '-166,287 -207,274 -207,298 -166,310',
    '218,243 210,221 204,217 201,196 197,193 194,195 194,210 190,213 190,256 200,253',
    '277,257 275,274 311,262 335,251 330,248 324,239 299,246',
    '190,288 226,274 231,295 190,310',
    '139,321 112,319 108,313 96,310 96,299 141,297',
    '92,248 114,194 113,191 93,194 93,209 87,219 89,248',
    '369,231 377,215 399,207 406,210 406,223 402,227 382,234 362,233 360,241 350,233 350,228 354,231',
    '-107,310 -114,317 -116,315 -116,299 -97,299 -95,297 -74,302 -78,317 -89,318 -94,310',
    '-78,194 -79,211 -75,215 -75,226 -111,191',
  ],
  owl: [
    '169,146 230,96 231,87 223,81 206,80 177,89 181,80 181,73 168,71 141,83 97,112 90,113 60,103 41,74 53,61 127,48 134,45 145,35 183,22 190,16 189,7 184,0 179,0 143,17 74,32 32,37 26,29 16,27 11,29 2,38 0,31 -7,30 -24,47 -61,56 -68,55 -77,47 -85,47 -94,57 -96,51 -103,49 -113,57 -119,68 -141,72 -152,72 -169,66 -213,44 -222,44 -229,48 -231,53 -230,61 -204,74 -192,83 -194,94 -200,99 -231,119 -231,127 -228,132 -214,134 -167,106 -116,94 -103,102 -89,105 -77,124 -80,130 -109,156 -128,188 -139,233 -135,277 -154,303 -167,338 -168,365 -165,384 -154,411 -138,433 -154,462 -154,468 -150,472 -154,483 -154,494 -150,500 -141,500 -133,495 -99,464 -61,475 -25,478 7,473 36,462 86,488 104,493 113,491 113,479 96,468 107,466 107,455 103,450 85,442 94,439 94,434 85,419 95,400 102,371 100,343 92,317 123,288 138,270 169,212 209,174 212,161 207,156 172,148',
    '2,83 -15,73 -47,80 -53,92 -36,107 -31,108 5,100 7,94',
  ],
  wolf: [
    '327,0 -327,0 -327,38 -66,38 195,38 202,57 211,65 226,68 231,72 232,103 224,130 211,142 157,182 155,178 158,169 174,140 174,128 120,39 119,39 118,38 87,38 55,38 55,43 56,48 67,62 79,68 92,68 97,72 114,102 120,124 115,139 77,179 64,200 54,229 49,258 12,248 10,245 16,239 15,234 -15,235 -17,231 -12,227 -12,223 -61,225 -64,223 -61,211 -75,212 -77,210 -76,190 -80,188 -78,168 -84,165 -84,141 -88,136 -98,46 -100,42 -103,38 -133,38 -164,38 -164,41 -164,44 -156,59 -147,65 -135,68 -131,72 -129,80 -130,133 -141,195 -146,183 -159,125 -183,41 -185,40 -187,38 -218,38 -249,38 -249,41 -249,45 -243,57 -231,66 -212,69 -208,74 -204,92 -200,128 -200,192 -204,223 -214,250 -221,259 -227,253 -232,253 -242,262 -255,281 -266,304 -274,292 -278,292 -286,306 -292,323 -299,320 -307,347 -311,346 -316,337 -320,337 -333,368 -349,384 -360,388 -376,388 -402,381 -414,381 -427,389 -429,403 -420,402 -419,409 -407,406 -382,418 -377,424 -380,430 -397,431 -416,428 -418,422 -431,426 -432,420 -436,420 -454,434 -468,458 -468,463 -464,466 -395,483 -379,505 -348,518 -345,521 -345,527 -354,561 -354,571 -345,568 -309,532 -301,580 -294,578 -277,556 -256,511 -243,504 -225,500 -227,494 -223,490 -194,485 -194,478 -191,476 -158,470 -125,469 -128,461 -125,458 -38,442 25,441 75,446 134,442 196,425 255,398 295,370 359,296 396,270 395,262 399,258 438,237 442,233 441,226 467,201 468,191 455,183 438,179 396,181 397,170 388,170 372,176 339,200 335,199 333,188 326,189 312,203 298,225 295,219 290,219 284,225 274,244 255,297 247,312 242,316 244,277 238,235 238,209 248,184 271,157 275,141 262,46 259,38 327,38',
  ],
};
