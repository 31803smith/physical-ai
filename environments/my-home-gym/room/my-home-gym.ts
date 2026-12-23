// Browser JavaScript. Metres, +Y up, +Z toward the open front.
// A home gym in an open-plan house, its garden doors wide open: a heavy bag hung from the roof, a deadlift platform, a squat rack,
// a full dumbbell rack and a kettlebell shelf, with trees outside. The lamp coaches from an oak bench.
export function build({ kit, THREE: T }) {
  const F = -0.75
  let seed = 7
  const rnd = (a = 0, b = 1) => { seed = (seed * 16807) % 2147483647; return a + (b - a) * (seed / 2147483647) }

  kit.room({
    floor: { width: 30, depth: 30, y: F, color: '#5f7f3c' },
    walls: false,
    light: { color: '#fff1d6', intensity: 2.1 },
  })
  // The kit always raises walls round its floor; out here there are none to see.
  kit.root.traverse((o) => {
    if (o.isMesh && (Math.abs(o.position.z) > 14 || Math.abs(o.position.x) > 14)) o.visible = false
  })
  kit.sky({ top: '#4f9bd9', horizon: '#e4f1e6', down: 1.5 })

  // ---- helpers
  const mat = (color, roughness = 0.8, metalness = 0, more = {}) => new T.MeshStandardMaterial({ color, roughness, metalness, ...more })
  const M = {
    rubber: mat('#1d1f22', 0.85), steel: mat('#c3c8ce', 0.3, 0.9), black: mat('#22262b', 0.45, 0.5), red: mat('#c2372b', 0.5, 0.2),
    wood: mat('#b07a45', 0.65), dark: mat('#6d4526', 0.8), bark: mat('#5b4330', 0.95), tile: mat('#3a3d40', 0.95), seam: mat('#2c2f31', 0.95),
    leather: mat('#8e2a20', 0.55), band: mat('#17181a', 0.6), chain: mat('#9aa0a6', 0.35, 0.9),
    plates: ['#c2372b', '#2458a6', '#e0b325', '#2f8a4b'].map((c) => mat(c, 0.6)),
  }
  const group = (x = 0, y = 0, z = 0, turn = 0) => {
    const g = new T.Group(); g.position.set(x, y, z); g.rotation.y = (turn * Math.PI) / 180; return g
  }
  const add = (g, geo, m, x, y, z, rx = 0, ry = 0, rz = 0) => {
    const mesh = new T.Mesh(geo, m); mesh.position.set(x, y, z); mesh.rotation.set(rx, ry, rz)
    mesh.castShadow = mesh.receiveShadow = true; g.add(mesh); return mesh
  }
  const box = (g, m, w, h, d, x, y, z) => add(g, new T.BoxGeometry(w, h, d), m, x, y, z)
  const rod = (g, m, r, len, x, y, z, axis = 'y') =>
    add(g, new T.CylinderGeometry(r, r, len, 20), m, x, y, z, axis === 'z' ? Math.PI / 2 : 0, 0, axis === 'x' ? Math.PI / 2 : 0)
  // The lamp's mount faces 0.36 rad to the right of +X and it turns only 22 degrees each way, so the house is set round it:
  // both lifters are in front of it, and it sits square on its bench. Everything below is laid out square to the house; TURN takes it to the world.
  const TURN = -90 - (0.36 * 180) / Math.PI, PIVOT = [-0.42, -0.1], TURNED = (TURN * Math.PI) / 180
  const world = (x, z) => {
    const dx = x - PIVOT[0], dz = z - PIVOT[1], c = Math.cos(TURNED), s = Math.sin(TURNED)
    return [PIVOT[0] + dx * c + dz * s, PIVOT[1] - dx * s + dz * c]
  }
  const spot = (x, y, z) => { const [a, b] = world(x, z); return [a, y, b] }
  const place = (g) => {
    g.position.set(...spot(g.position.x, g.position.y, g.position.z)); g.rotation.y += TURNED
    kit.root.add(g); kit.decor(g)
  }

  // A loaded barbell along x; plates is [radius, colour index, thickness] from the inside out.
  const barbell = (g, x, y, z, plates) => {
    rod(g, M.steel, 0.014, 2.1, x, y, z, 'x')
    for (const s of [-1, 1]) {
      rod(g, M.steel, 0.025, 0.4, x + s * 0.86, y, z, 'x')
      let at = 0.69
      for (const [r, c, t] of plates) {
        rod(g, M.plates[c], r, t, x + s * (at + t / 2), y, z, 'x')
        rod(g, M.black, r * 0.45, t + 0.006, x + s * (at + t / 2), y, z, 'x')
        at += t + 0.006
      }
      rod(g, M.black, 0.035, 0.03, x + s * (at + 0.02), y, z, 'x')
    }
  }
  const dumbbell = (g, x, y, z, size) => { // lies along z
    rod(g, M.steel, 0.014, 0.2, x, y, z, 'z')
    for (const s of [-1, 1]) {
      const head = add(g, new T.CylinderGeometry(size, size, size * 1.25, 6), M.rubber, x, y, z + s * (0.06 + size * 0.62), Math.PI / 2, Math.PI / 6)
      head.castShadow = true
      rod(g, M.steel, size * 0.45, 0.006, x, y, z + s * (0.06 + size * 1.26), 'z')
    }
  }
  const kettlebell = (g, x, y, z, size, colour) => {
    const iron = mat('#2a2c30', 0.5, 0.5)
    add(g, new T.SphereGeometry(size, 24, 18), iron, x, y + size * 0.92, z)
    add(g, new T.TorusGeometry(size * 0.62, size * 0.15, 10, 24, Math.PI), iron, x, y + size * 1.72, z).scale.y = 1.15
    rod(g, mat(colour, 0.6), size * 1.01, size * 0.24, x, y + size * 0.92, z)
  }

  // The lamp can't leave its mount, so the gym is set out from it: the floor's middle is (X, Z), and the
  // bench stands front and centre: the lamp is the star. Every station is square to the floor and stands on its tile lines.
  const X = -0.05, Z = -2.85

  // ---- the training floor: rubber tiles laid in the house's oak floor
  const deck = group(X, F, Z)
  box(deck, M.tile, 7.35, 0.02, 3.7, 0, 0, -1.15)
  for (let i = -3; i < 3; i++) box(deck, M.seam, 0.012, 0.022, 3.7, (i + 0.5) * 1.05, 0.0005, -1.15)
  for (let i = -2; i <= 0; i++) box(deck, M.seam, 7.35, 0.022, 0.012, 0, 0.0005, i * 1.05)
  for (const s of [-1, 1]) { box(deck, M.dark, 7.55, 0.03, 0.08, 0, 0.005, -1.15 + s * 1.89); box(deck, M.dark, 0.08, 0.03, 3.7, s * 3.715, 0.005, -1.15) }
  place(deck)

  // ---- the lamp's bench
  kit.table({ id: 'bench', position: spot(-0.4, F, -0.18), turn: TURN, size: [1.35, 0.75, 0.6], color: '#a8713f' })
  kit.lampSpot({ position: [-0.42, 0, -0.1], turn: TURN, color: '#2f4a3a' })
  kit.cylinder({ id: 'bottle', position: spot(0.2, 0, -0.26), size: [0.07, 0.21, 0.07], mass: 0.4, color: '#2f7fb5' })
  const towel = group(-0.92, 0, -0.24, 8)
  for (let i = 0; i < 3; i++) box(towel, mat('#e8efe9', 0.95), 0.3, 0.025, 0.2, 0, 0.013 + i * 0.025, 0)
  place(towel)

  // ---- the mat where you train, turned toward the lamp
  const yoga = group(X - 2.45, F + 0.012, Z + 3.05, 90)
  box(yoga, mat('#2e7d74', 0.95), 0.66, 0.008, 1.8, 0, 0.004, 0)
  place(yoga)

  // ---- deadlift area: a platform with an oak lane, a loaded bar, chalk
  const lift = group(X - 0.45, F + 0.01, Z - 1.9)
  box(lift, M.dark, 2.7, 0.06, 1.9, 0, 0.03, 0)
  box(lift, M.wood, 1.24, 0.014, 1.8, 0, 0.066, 0)
  for (let i = -3; i <= 3; i++) box(lift, M.dark, 0.006, 0.0145, 1.8, i * 0.177, 0.0662, 0)
  for (const s of [-1, 1]) box(lift, M.rubber, 0.66, 0.02, 1.8, s * 0.98, 0.069, 0)
  const liftBar = new T.Group()
  barbell(liftBar, 0, 0, 0, [[0.225, 0, 0.055], [0.225, 1, 0.045], [0.16, 2, 0.03]])
  liftBar.position.set(0, 0.305, 0.25)
  lift.add(liftBar)
  const chalk = group(1.55, 0, 0.8)
  rod(chalk, M.black, 0.13, 0.5, 0, 0.25, 0); rod(chalk, mat('#f3f3ee', 1), 0.115, 0.02, 0, 0.5, 0)
  lift.add(chalk)
  place(lift)

  // ---- squat rack: four uprights, pull-up bar, safeties, a bar on the hooks, plates on the back posts
  const rack = group(X + 1.95, F + 0.01, Z - 1.9)
  for (const x of [-0.58, 0.58]) {
    for (const z of [-0.6, 0.45]) {
      box(rack, M.black, 0.075, 2.25, 0.075, x, 1.125, z)
      for (let h = 0; h < 12; h++) rod(rack, M.steel, 0.011, 0.078, x, 0.45 + h * 0.13, z, 'z')
    }
    box(rack, M.black, 0.075, 0.075, 1.4, x, 0.04, -0.05)
    box(rack, M.black, 0.075, 0.075, 1.0, x, 2.21, -0.07)
    box(rack, M.red, 0.06, 0.07, 0.98, x, 0.6, -0.07)
    box(rack, M.red, 0.05, 0.1, 0.12, x, 1.36, 0.36)
    for (const [y, r, c] of [[0.55, 0.2, 0], [1.05, 0.2, 1], [1.5, 0.15, 3]]) {
      const out = Math.sign(x)
      rod(rack, M.steel, 0.02, 0.2, x + out * 0.13, y, -0.6, 'x')
      for (let p = 0; p < 2; p++) rod(rack, M.plates[c], r, 0.045, x + out * (0.075 + p * 0.055), y, -0.6, 'x')
    }
  }
  rod(rack, M.steel, 0.018, 1.16, 0, 2.2, 0.38, 'x')
  box(rack, M.black, 1.16, 0.075, 0.075, 0, 2.21, -0.6)
  box(rack, M.black, 1.16, 0.075, 0.075, 0, 0.04, -0.6)
  const squatBar = new T.Group()
  barbell(squatBar, 0, 0, 0, [[0.225, 0, 0.05], [0.18, 2, 0.035]])
  squatBar.position.set(0, 1.43, 0.36) // on the hooks, inside the front uprights
  rack.add(squatBar)
  place(rack)

  // ---- dumbbells: three sloping tiers, light on top, heavy below, all lined up
  const bells = group(X - 3.35, F + 0.01, Z - 0.35, 90)
  for (const x of [-0.95, 0.95]) {
    box(bells, M.black, 0.07, 1.12, 0.07, x, 0.56, -0.18)
    box(bells, M.black, 0.07, 0.06, 0.66, x, 0.03, 0.02)
  }
  ;[[0.98, -0.1, 0.045, 9], [0.64, 0.02, 0.06, 8], [0.3, 0.14, 0.076, 7]].forEach(([y, z, size, n]) => {
    for (const s of [-1, 1]) box(bells, M.black, 1.95, 0.05, 0.05, 0, y - 0.03 + (s < 0 ? 0.03 : 0), z + s * 0.1)
    box(bells, M.red, 1.95, 0.05, 0.012, 0, y - 0.03, z + 0.132)
    for (let i = 0; i < n; i++) dumbbell(bells, -0.84 + (i * 1.68) / (n - 1), y + size + 0.005, z, size)
  })
  place(bells)

  // ---- kettlebells 8 to 32 kg, small to large, on a low timber shelf
  const shelf = group(X + 3.15, F + 0.01, Z - 0.35, -90)
  box(shelf, M.wood, 1.7, 0.05, 0.32, 0, 0.36, 0)
  box(shelf, M.wood, 1.7, 0.05, 0.32, 0, 0.08, 0)
  for (const x of [-0.8, 0.8]) box(shelf, M.dark, 0.07, 0.4, 0.32, x, 0.2, 0)
  ;['#e78bb0', '#2458a6', '#e0b325', '#7a4fb0', '#2f8a4b', '#d9772b', '#c2372b'].forEach((c, i) =>
    kettlebell(shelf, -0.68 + i * 0.225, 0.385, 0, 0.062 + i * 0.006, c))
  for (let i = 0; i < 4; i++) add(shelf, new T.SphereGeometry(0.115, 24, 18), M.plates[i], -0.54 + i * 0.36, 0.22, 0)
  place(shelf)

  // ---- the heavy bag, on a chain from the second roof beam, free to swing
  const bag = group(X - 2.12, F + 0.01, Z - 2.05, 90), swing = group(0, 2.86, 0), sack = group(0, -0.46, 0)
  bag.add(swing); swing.add(sack)
  box(bag, M.black, 0.16, 0.02, 0.1, 0, 2.86, 0)
  rod(sack, M.chain, 0.012, 0.46, 0, 0.23, 0)
  for (let i = 0; i < 4; i++) { // four chains to one ring
    const a = (i * Math.PI) / 2 + 0.78
    const c = rod(sack, M.chain, 0.008, 0.4, Math.cos(a) * 0.08, -0.37, Math.sin(a) * 0.08)
    c.rotation.set(-Math.sin(a) * 0.42, 0, Math.cos(a) * 0.42)
  }
  rod(sack, M.chain, 0.012, 0.18, 0, -0.1, 0)
  rod(sack, M.leather, 0.175, 1.2, 0, -1.16, 0); rod(sack, M.band, 0.165, 0.03, 0, -0.555, 0)
  for (const y of [0.86, 1.6]) rod(sack, M.band, 0.178, 0.07, 0, y - 2.4, 0)
  place(bag)

  // ---- the house: oak floor, two walls, roof beams, and the whole garden side folded open
  const H = { wall: mat('#efe6d6', 0.95), trim: mat('#fbf7ee', 0.7), oak: mat('#b98a58', 0.6), joint: mat('#7d5836', 0.9), glass: mat('#dff1f2', 0.08, 0, { transparent: true, opacity: 0.22 }) }
  const TOP = 2.95, SIDE = 3.95
  const house = group(X, F, Z), sides = { left: group(), right: group() }
  house.add(sides.left, sides.right)
  box(house, H.oak, SIDE * 2, 0.012, 8.2, 0, 0.001, 0.65)
  for (let i = -19; i <= 19; i++) box(house, H.joint, 0.005, 0.0125, 8.2, i * 0.2, 0.0016, 0.65)
  const doorZ = -2.45, doorW = 0.95
  // left wall whole; right wall with a doorway into the rest of the house
  box(sides.left, H.wall, 0.12, TOP, 8.2, -SIDE, TOP / 2, 0.65)
  const back = doorZ - doorW / 2 + 3.45, front = 4.75 - doorZ - doorW / 2
  box(sides.right, H.wall, 0.12, TOP, back, SIDE, TOP / 2, -3.45 + back / 2)
  box(sides.right, H.wall, 0.12, TOP, front, SIDE, TOP / 2, 4.75 - front / 2)
  box(sides.right, H.wall, 0.12, TOP - 2.1, doorW, SIDE, (TOP + 2.1) / 2, doorZ)
  for (const s of [-1, 1]) box(sides.right, H.trim, 0.16, 2.14, 0.07, SIDE - 0.01, 1.07, doorZ + s * (doorW / 2 + 0.02))
  box(sides.right, H.trim, 0.16, 0.08, doorW + 0.11, SIDE - 0.01, 2.14, doorZ)
  box(sides.right, mat('#ffdca6', 1, 0, { emissive: '#ffb765', emissiveIntensity: 0.55 }), 0.02, 2.1, doorW + 0.3, SIDE + 0.5, 1.05, doorZ) // the hall light is on
  box(sides.right, H.oak, 0.6, 0.012, doorW, SIDE + 0.2, 0.004, doorZ)
  for (const [x, z, l] of [[-SIDE + 0.075, 0.65, 8.2], [SIDE - 0.075, 4.75 - front / 2, front]]) box(x < 0 ? sides.left : sides.right, H.trim, 0.03, 0.12, l, x, 0.06, z)
  // roof beams, open between, on a timber plate along each wall
  for (const s of [-1, 1]) box(house, M.wood, 0.18, 0.14, 8.4, s * SIDE, TOP + 0.05, 0.65)
  for (let i = 0; i < 7; i++) box(house, M.wood, SIDE * 2 + 0.3, 0.17, 0.1, 0, TOP + 0.02, -3.4 + i * 1.35)
  // garden doors, folded back to each side, and linen curtains
  for (const s of [-1, 1]) {
    for (let i = 0; i < 2; i++) {
      const pane = group(s * (SIDE - 0.13 - i * 0.12), 0, -3.62, s * -78)
      for (const e of [-1, 1]) { box(pane, M.black, 0.05, 2.75, 0.04, e * 0.4, 1.4, 0); box(pane, M.black, 0.8, 0.05, 0.04, 0, 1.4 + e * 1.36, 0) }
      box(pane, H.glass, 0.76, 2.7, 0.01, 0, 1.4, 0).castShadow = false
      house.add(pane)
    }
    const cloth = new T.PlaneGeometry(0.62, 2.78, 60, 1), at = cloth.attributes.position
    for (let i = 0; i < at.count; i++) at.setZ(i, Math.sin(at.getX(i) * 62) * 0.035)
    cloth.computeVertexNormals()
    add(house, cloth, mat('#f4ecdc', 1, 0, { side: T.DoubleSide }), s * (SIDE - 0.4), 1.43, -3.3)
  }
  rod(house, M.black, 0.014, SIDE * 2 - 0.1, 0, 2.83, -3.3, 'x')
  // left wall: a window, and the family's pictures over the dumbbells
  const hung = group(-SIDE + 0.07, 0, 0, 90)
  const frame = (x, y, w, h, colour, shape) => {
    box(hung, M.dark, w, h, 0.025, x, y, 0.012); box(hung, H.trim, w - 0.05, h - 0.05, 0.006, x, y, 0.026)
    box(hung, mat(colour, 0.9), w - 0.15, h - 0.15, 0.004, x, y, 0.031); shape?.(x, y)
  }
  frame(1.15, 1.85, 0.5, 0.66, '#e8b66a', (x, y) => rod(hung, mat('#c2553b', 0.9), 0.1, 0.003, x, y + 0.05, 0.034, 'z'))
  frame(0.52, 1.95, 0.46, 0.46, '#7fa58c', (x, y) => box(hung, mat('#2f5a4a', 0.9), 0.3, 0.1, 0.003, x, y - 0.1, 0.034))
  frame(0.52, 1.46, 0.46, 0.34, '#c9d9e6')
  frame(-0.05, 1.8, 0.42, 0.58, '#d98f7a', (x, y) => rod(hung, mat('#f6e6c8', 0.9), 0.07, 0.003, x, y - 0.04, 0.034, 'z'))
  // by the door: a clock, a mat and two pairs of slippers
  rod(hung, M.black, 0.17, 0.03, 2.05, 2.1, 0.015, 'z'); rod(hung, H.trim, 0.15, 0.006, 2.05, 2.1, 0.033, 'z')
  box(hung, M.black, 0.012, 0.1, 0.004, 2.05, 2.145, 0.038); box(hung, M.black, 0.08, 0.012, 0.004, 2.085, 2.1, 0.038)
  sides.left.add(hung)
  box(house, mat('#a4573f', 1), 0.55, 0.014, 0.85, SIDE - 0.42, 0.014, doorZ)
  ;[['#3d6ea8', 0], ['#e58fa6', 0.24]].forEach(([c, z]) => {
    for (const s of [-1, 1]) {
      box(house, mat(c, 0.9), 0.24, 0.022, 0.085, SIDE - 0.42, 0.033, doorZ - 0.14 + z + s * 0.052)
      box(house, mat(c, 0.9), 0.1, 0.05, 0.095, SIDE - 0.48, 0.055, doorZ - 0.14 + z + s * 0.052)
    }
  })
  place(house)
  kit.plant({ id: 'fern', position: spot(X - SIDE + 0.45, F + 0.008, Z - 2.75), size: [0.62, 1.25, 0.62], color: '#bd5f3b' })
  // lamps on long cords; the middle one hangs over the coach
  ;[[-2.6, -0.95], [-0.22, 0.45], [2.2, -0.95]].forEach(([x, z], i) => kit.pendant({ id: `pendant${i}`, position: spot(X + x, F + 2.52, Z + z), size: [0.34, 0.4, 0.34], color: '#c98a3c', power: 1 }))

  // ---- the forest: leaves are instanced cards round soft dark cores
  const leaf = new T.Shape(); leaf.moveTo(0, -0.5); leaf.quadraticCurveTo(0.34, 0, 0, 0.5); leaf.quadraticCurveTo(-0.34, 0, 0, -0.5)
  const leafGeo = new T.ShapeGeometry(leaf, 3)
  const cards = [], blobs = [], trunks = []
  const clump = (x, y, z, r, n, size, hue) => {
    blobs.push([x, y, z, r * 0.7, hue])
    for (let i = 0; i < n; i++) {
      const u = rnd(-1, 1), a = rnd(0, Math.PI * 2), q = Math.sqrt(1 - u * u), d = r * rnd(0.62, 1.1)
      cards.push([x + q * Math.cos(a) * d, y + u * d * 0.85, z + q * Math.sin(a) * d, size * rnd(0.7, 1.35), hue + rnd(-0.025, 0.025), rnd(0.2, 0.36) + u * 0.06])
    }
  }
  const tree = (x, z, h) => {
    const hue = rnd(0.27, 0.35), r = h * rnd(0.2, 0.25)
    trunks.push([x, z, h * 0.72, h * 0.026])
    clump(x, F + h * 0.8, z, r, 620, 0.3, hue)
    for (let i = 0; i < 4; i++) {
      const a = (i * Math.PI) / 2 + rnd(0, 1)
      clump(x + Math.cos(a) * r * 0.85, F + h * rnd(0.6, 0.76), z + Math.sin(a) * r * 0.85, r * rnd(0.6, 0.85), 340, 0.28, hue)
    }
  }
  // a far treeline closes the horizon
  for (let i = 0; i < 46; i++) clump(-19 + i * 0.85, F + rnd(0.6, 2.6), -12.5 + rnd(-0.6, 0.6), rnd(1, 1.6), 60, 0.5, rnd(0.25, 0.34))
  const bush = (x, z, r) => clump(x, F + r * 0.55, z, r, 300, 0.17, rnd(0.26, 0.36))
  for (let i = 0; i < 13; i++) tree(-9.6 + i * 1.6 + rnd(-0.3, 0.3), -6.3 + rnd(-0.6, 0.5), rnd(4.2, 6.2))
  for (let i = 0; i < 11; i++) tree(-11 + i * 2.2 + rnd(-0.5, 0.5), -9.5 + rnd(-0.8, 0.8), rnd(6.5, 8.5))
  for (const s of [-1, 1]) for (let i = 0; i < 4; i++) tree(s * (6.3 + rnd(0, 0.9)), -4 + i * 2.1, rnd(4, 5.6))
  for (let i = 0; i < 17; i++) bush(-7.6 + i * 0.95 + rnd(-0.2, 0.2), -4.75 + rnd(-0.35, 0.25), rnd(0.3, 0.62))
  for (const s of [-1, 1]) for (let i = 0; i < 6; i++) bush(s * (4.95 + rnd(0, 0.35)), -3.6 + i * 1.05, rnd(0.26, 0.5))

  const dummy = new T.Object3D(), tint = new T.Color()
  const instanced = (geo, m, list, set) => {
    const mesh = new T.InstancedMesh(geo, m, list.length)
    list.forEach((item, i) => { dummy.position.set(0, 0, 0); dummy.rotation.set(0, 0, 0); dummy.scale.set(1, 1, 1); set(item); dummy.updateMatrix(); mesh.setMatrixAt(i, dummy.matrix); mesh.setColorAt(i, tint) })
    mesh.frustumCulled = false; return mesh
  }
  const forest = group()
  forest.add(instanced(leafGeo, new T.MeshStandardMaterial({ roughness: 0.75, side: T.DoubleSide }), cards, ([x, y, z, s, h, l]) => {
    dummy.position.set(x, y, z); dummy.rotation.set(rnd(0, 6), rnd(0, 6), rnd(0, 6)); dummy.scale.setScalar(s); tint.setHSL(h, 0.58, l)
  }))
  forest.add(instanced(new T.IcosahedronGeometry(1, 2), new T.MeshStandardMaterial({ roughness: 1 }), blobs, ([x, y, z, r, h]) => {
    dummy.position.set(x, y, z); dummy.scale.set(r, r * 0.85, r); tint.setHSL(h, 0.5, 0.07)
  }))
  forest.add(instanced(new T.CylinderGeometry(0.6, 1, 1, 9), new T.MeshStandardMaterial({ roughness: 0.95 }), trunks, ([x, z, h, r]) => {
    dummy.position.set(x, F + h / 2, z); dummy.scale.set(r, h, r); tint.set('#5b4330')
  }))
  const blades = []
  while (blades.length < 5200) {
    const x = rnd(-9, 9), z = rnd(-6, 5)
    if (Math.abs(x) > 4.1 || z < -4.15 || z > 4.25) blades.push([x, z, rnd(0.05, 0.15)])
  }
  const blade = new T.ConeGeometry(0.011, 1, 3); blade.translate(0, 0.5, 0)
  forest.add(instanced(blade, new T.MeshStandardMaterial({ roughness: 0.9 }), blades, ([x, z, h]) => {
    dummy.position.set(x, F, z); dummy.rotation.set(rnd(-0.35, 0.35), rnd(0, 6), rnd(-0.35, 0.35)); dummy.scale.set(1, h, 1); tint.setHSL(rnd(0.22, 0.29), 0.5, rnd(0.24, 0.4))
  }))
  forest.position.set(X, 0, Z + 0.6)
  place(forest)

  kit.sign({ id: 'name', position: spot(X - 0.45, 1.35, Z - 2.88), turn: TURN, size: [1.5, 0.36, 0.06], color: '#6d4526', ink: '#fff1c6', text: 'HOME GYM' })
  const posts = group(X - 0.45, F, Z - 2.91)
  for (const s of [-1, 1]) box(posts, M.dark, 0.09, 2.55, 0.09, s * 0.82, 1.275, 0)
  place(posts)

  // ---- morning sun through the leaves
  const sun = new T.DirectionalLight('#ffe9c2', 2.2)
  sun.position.set(...spot(X - 5, 8, Z + 6)); sun.target.position.set(...spot(X, F, Z)); sun.castShadow = true
  sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02
  Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 22 })
  kit.root.add(sun, sun.target, new T.HemisphereLight('#e2f0ff', '#5c6c38', 1.25))

  // ---- the two who train: gym clothes on her, shorts and a trained build on him, once each has walked in
  const { tailor, wear } = wardrobe(T)
  const cast = { 'person-you': ['casual-woman', 'woman'], 'person-nam': ['beach', 'man'], 'person-trang': ['punk-woman', 'boxer'] }
  // At the platform he pulls the bar off the floor; in the rack she squats with it on her back. Away from
  // their station they move as the scene says, and the bar waits where it was racked.
  const { measure, lifts, pose, rep } = trainer(T), { smooth, mix } = trainer
  const stations = {
    woman: { at: rack.localToWorld(new T.Vector3(0, 0, -0.05)), bar: squatBar, home: squatBar.position.clone(), up: 0.01, beat: [0.7, 1.5, 0.2, 1.1], lift: (rest, u) => lifts.squat(rest, u) },
    boxer: { at: bag.localToWorld(new T.Vector3(0, 0, -0.76)), up: 0.01 },
    man: { at: lift.localToWorld(new T.Vector3(0, 0, -0.1)), bar: liftBar, home: liftBar.position.clone(), up: 0.083, beat: [0.8, 1.3, 0.8, 1.5], lift: (rest, u, k) => lifts.deadlift(rest, u, 0.232 / k) },
  }
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches
  // In a practice each rep is called on gym/move {who, to, takes}: 0 is the start of the lift, 1 the end of it.
  // Left alone, they do rep after rep.
  const clock = () => performance.now() / 1000
  const along = (s, t) => mix(s.cue.from, s.cue.to, smooth((t - s.cue.at) / s.cue.takes))
  const onMove = (m) => {
    const s = { you: stations.woman, nam: stations.man }[m?.who], t = clock()
    if (s) s.cue = { from: s.cue ? along(s, t) : s.u ?? 0, to: m.to ?? 0, takes: Math.max(0.05, m.takes ?? 1), at: t }
  }
  const effort = (s) => {
    const t = clock()
    if (s.cue && t - s.cue.at > 15) { s.cue = null; s.since = t }
    return s.cue ? along(s, t) : still ? 0.5 : rep(t - (s.since ?? 0), ...s.beat)
  }
  // She works a combination; each punch that lands sets the bag swinging.
  const COMBO = [[0.3, 'L'], [0.72, 'R'], [1.6, 'L'], [1.9, 'L'], [2.28, 'R']], ROUND = 3.1
  const swinging = { angle: 0, speed: 0, at: 0 }
  const box3 = (s, rest, k) => {
    const t = still ? 0.72 : clock(), now = t % ROUND, dt = Math.min(0.05, Math.max(0, t - swinging.at))
    const out = { L: 0, R: 0 }
    for (const [hit, hand] of COMBO) {
      out[hand] = Math.max(out[hand], now < hit ? smooth(1 - (hit - now) / 0.13) : smooth(1 - (now - hit) / 0.24))
      if (dt && now >= hit && now - dt < hit) swinging.speed += hand === 'R' ? 0.5 : 0.28
    }
    swinging.speed += (-14 * swinging.angle - 1.5 * swinging.speed) * dt
    swinging.angle += swinging.speed * dt; swinging.at = t
    swing.rotation.x = -swinging.angle
    return lifts.punch(rest, out, t, 0.76 / k - 0.175 - 0.075)
  }
  const train = (person, kind) => {
    const s = stations[kind], rest = outfits[kind].rest
    const here = person?.visible && Math.hypot(person.position.x - s.at.x, person.position.z - s.at.z) < 0.12
    s.now = null
    if (!here) return s.bar?.position.copy(s.home)
    const k = person.scale.y
    if (kind === 'boxer') { s.now = box3(s, rest, k); return }
    s.u = effort(s)
    s.now = s.lift(rest, s.u, k)
    s.bar.position.copy(s.now.bar).multiplyScalar(k).applyQuaternion(person.quaternion).add(person.position)
    s.bar.position.y += s.up
    s.bar.parent.worldToLocal(s.bar.position)
  }
  // The viewer poses everyone each frame; a lift goes on top just as they are drawn, then the bones go back.
  const coachBones = (person, kind) => {
    const bones = {}, all = [], update = person.updateMatrixWorld
    person.traverse((o) => { if (o.isBone) { bones[o.name] = o; all.push([o, o.position.clone(), o.quaternion.clone()]) } })
    person.updateMatrixWorld = function (force) {
      const s = stations[kind]
      if (!s.now) return update.call(this, force)
      for (const [bone, p, q] of all) { p.copy(bone.position); q.copy(bone.quaternion) }
      pose(bones, outfits[kind].rest, s.now, s.up / this.scale.y)
      update.call(this, true)
      for (const [bone, p, q] of all) { bone.position.copy(p); bone.quaternion.copy(q) }
    }
  }

  const gloves = (person, rest) => {
    for (const [e, s] of [['L', 1], ['R', -1]]) {
      const bone = person.getObjectByName('Wrist' + e), size = rest.order.find((o) => o[0] === 'Wrist' + e)[3]
      const glove = new T.Group(), leather = mat('#d3262b', 0.35)
      add(glove, new T.SphereGeometry(1, 24, 18), leather, s * 0.085, 0, 0).scale.set(0.088, 0.066, 0.072)
      add(glove, new T.SphereGeometry(1, 16, 12), leather, s * 0.055, -0.02, 0.055).scale.set(0.05, 0.03, 0.03)
      rod(glove, mat('#f4f0e8', 0.7), 0.043, 0.07, -s * 0.01, 0, 0, 'x')
      glove.quaternion.copy(rest.spin['Wrist' + e]).invert(); glove.scale.setScalar(1 / size)
      bone.add(glove)
    }
  }

  const outfits = {}, dressed = new WeakSet()
  for (const [file, kind] of Object.values(cast)) {
    kit.characterModel(file).then((source) => { outfits[kind] = { clothes: tailor(source, kind), rest: measure(source) } }).catch((error) => console.warn('No gym clothes', error))
  }
  const dress = () => {
    let scene = kit.root
    while (scene.parent) scene = scene.parent
    for (const [name, [, kind]] of Object.entries(cast)) {
      const person = outfits[kind] && scene.getObjectByName(name)
      if (person && !dressed.has(person)) { dressed.add(person); wear(person, outfits[kind].clothes, kind); if (kind === 'boxer') gloves(person, outfits[kind].rest); coachBones(person, kind) }
      if (outfits[kind]) train(person, kind)
    }
  }

  // The viewer lets a drag turn the camera through 106 degrees. Here the same drag goes twice as far, round the
  // middle of the view, from outside one wall to outside the other; the wall in the way steps aside.
  const VIEW = { at: world(-0.42, Z + 0.55), open: 0 }
  const DRAG = { middle: 0.315, half: 0.925 }, GAIN = (110 * Math.PI) / 180 / DRAG.half
  const up = new T.Vector3(0, 1, 0), spin = new T.Matrix4(), eye = new T.Vector3()
  let camera = null, moved = null
  const roam = (cam) => {
    camera = cam; moved = cam.updateMatrixWorld
    cam.updateMatrixWorld = function (force) {
      moved.call(this, force)
      const [x, z] = VIEW.at, drag = Math.atan2(this.position.x - x, this.position.z - z)
      const more = TURNED + (drag - DRAG.middle) * GAIN - drag
      spin.makeTranslation(x, 0, z).multiply(new T.Matrix4().makeRotationAxis(up, more)).multiply(new T.Matrix4().makeTranslation(-x, 0, -z))
      this.matrixWorld.premultiply(spin)
      this.matrixWorldInverse.copy(this.matrixWorld).invert()
      house.worldToLocal(eye.setFromMatrixPosition(this.matrixWorld))
      sides.left.visible = eye.x > -SIDE
      sides.right.visible = eye.x < SIDE
    }
  }
  const scout = add(house, new T.BoxGeometry(0.01, 0.01, 0.01), M.dark, 0, -0.02, 0)
  scout.frustumCulled = false
  scout.onBeforeRender = (renderer, scene, cam) => { if (!camera && cam.isPerspectiveCamera && Math.abs(cam.near - 0.05) < 1e-6) roam(cam) }
  const dispose = () => { if (camera) camera.updateMatrixWorld = moved }

  return kit.finish({ update: dress, dispose, topics: ['gym/move'], onTopic: (topic, m) => { if (topic === 'gym/move') onMove(m) }, view: { back: 3.3, up: 0.12, overview: { x: VIEW.at[0], z: VIEW.at[1], azimuth: DRAG.middle + (VIEW.open * Math.PI) / 180 / GAIN } } })
}

// Gym clothes and a trained build for the kit's CC0 characters. Everything is worked out on the character's
// rest pose (a T-pose, 1.75 m tall, facing +z), so it follows the body however it moves.
function wardrobe(T) {
  const HEIGHT = 1.75
  const bump = (d, s) => Math.exp(-(d * d) / (2 * s * s))

  // How far the skin of a trained man stands out, in metres, at a rest point p with outward normal n.
  const muscle = (p, n) => {
    const x = Math.abs(p.x), y = p.y, front = Math.max(0, n.z), back = Math.max(0, -n.z), side = Math.abs(n.x)
    let d = 0
    if (x < 0.24) {
      d += 0.034 * front * bump(x - 0.085, 0.05) * (y > 1.2 ? bump(y - 1.255, 0.055) : bump(y - 1.2, 0.013) * 0.61) // chest
      for (const row of [1.155, 1.085, 1.015]) d += 0.011 * front * bump(x - 0.036, 0.02) * bump(y - row, 0.021) // abs
      d += 0.024 * side * bump(y - 1.2, 0.07) + 0.016 * back * bump(x - 0.1, 0.05) * bump(y - 1.22, 0.08) // lats
      d -= 0.01 * side * bump(y - 1.02, 0.05) // waist
      d += 0.016 * Math.max(0, n.y) * bump(x - 0.085, 0.04) * bump(y - 1.4, 0.04) // traps
    }
    d += 0.021 * bump(x - 0.215, 0.042) * (y > 1.24 ? 1 : 0.2) // shoulders
    if (x > 0.2) d += 0.022 * bump(x - 0.33, 0.05) * (0.55 + 0.45 * Math.abs(n.y)) + 0.012 * bump(x - 0.48, 0.045) // arms
    if (y < 0.55 && x < 0.3) d += 0.016 * back * bump(y - 0.36, 0.07) + 0.005 * side * bump(y - 0.36, 0.08) // calves
    if (y < 0.1) d += 0.006 // shoes
    return d
  }

  // Colours by place on the body: sharp edges at any mesh resolution.
  const PAINT = {
    man: `
      float x = abs(vRest.x), y = vRest.y, z = vRest.z;
      vec3 skin = vec3(0.50, 0.29, 0.165);
      if (zone == 0) {
        float s = 1.0;
        if (z > 0.02 && x < 0.2) {
          float torso = smoothstep(0.95, 0.99, y) * (1.0 - smoothstep(1.30, 1.34, y));
          s -= 0.30 * torso * exp(-pow(x / 0.0055, 2.0));                                                    // midline
          float under = 1.197 + 0.35 * max(0.0, x - 0.08) + 0.12 * max(0.0, 0.04 - x);
          s -= 0.34 * exp(-pow((y - under) / 0.0075, 2.0)) * smoothstep(0.006, 0.03, x) * (1.0 - smoothstep(0.12, 0.155, x)); // under the chest
          float rows = exp(-pow((y - 1.12) / 0.005, 2.0)) + exp(-pow((y - 1.05) / 0.005, 2.0));
          s -= 0.24 * rows * (1.0 - smoothstep(0.05, 0.068, x));                                             // abs
          s -= 0.20 * exp(-pow((x - 0.07) / 0.007, 2.0)) * smoothstep(0.97, 1.0, y) * (1.0 - smoothstep(1.15, 1.18, y));
        }
        if (z < -0.01 && x < 0.2) s -= 0.26 * exp(-pow(x / 0.007, 2.0)) * smoothstep(0.98, 1.02, y) * (1.0 - smoothstep(1.34, 1.4, y)); // spine
        s -= 0.16 * exp(-pow((x - 0.262) / 0.007, 2.0));                                                      // shoulder to arm
        diffuseColor.rgb = skin * s;
      } else if (zone == 1) diffuseColor.rgb = vec3(0.012, 0.014, 0.018);                                      // shorts
      else if (zone == 2) diffuseColor.rgb = vec3(0.60, 0.05, 0.03);                                           // their stripes
      if (y < 0.115 && zone != 3) diffuseColor.rgb = y < 0.022 ? vec3(0.75) : y > 0.1 ? vec3(0.7) : vec3(0.02, 0.022, 0.028);`,
    woman: `
      float x = abs(vRest.x), y = vRest.y, z = vRest.z;
      vec3 skin = vec3(0.60, 0.385, 0.25), top = vec3(0.68, 0.075, 0.09), tight = vec3(0.03, 0.035, 0.075);
      if (zone == 0) {
        diffuseColor.rgb = skin;
        float neck = z > 0.0 ? 1.325 : 1.345;
        float scoop = neck + 9.0 * x * x;
        bool cloth = y > 1.165 && y < scoop && x < 0.112 + 1.6 * max(0.0, 1.285 - y);
        if (cloth) diffuseColor.rgb = y < 1.185 ? vec3(0.8) : top;
        if (y < 1.115) diffuseColor.rgb = tight;
      } else if (zone == 1) {
        diffuseColor.rgb = tight;
        if (y > 0.2 && y < 0.225) diffuseColor.rgb = top;
      } else if (zone == 2) diffuseColor.rgb = y < 0.03 ? vec3(0.8) : vec3(0.68, 0.075, 0.09);
      else if (zone == 3) diffuseColor.rgb = abs(y - 1.655 + 0.12 * z) < 0.013 ? top : vec3(0.055, 0.026, 0.014);`,
  }
  PAINT.boxer = `
      if (zone == 0) diffuseColor.rgb = vec3(0.46, 0.27, 0.17);
      else if (zone == 1) diffuseColor.rgb = vRest.y > 0.93 || (vRest.y > 0.42 && vRest.y < 0.445) ? vec3(0.02, 0.42, 0.40) : vec3(0.018, 0.02, 0.026);
      else if (zone == 2) diffuseColor.rgb = vRest.y < 0.04 ? vec3(0.8) : vec3(0.02, 0.42, 0.40);
      else if (zone == 4) diffuseColor.rgb = vec3(0.02, 0.42, 0.40);
      else diffuseColor.rgb = vec3(0.025);`
  const ZONES = {
    boxer: (part, m) => /Legs/.test(part) ? 1 : /Feet/.test(part) ? 2 : /Skin/.test(m) ? 0 : /Head/.test(part) ? -1 : /Pink/.test(m) ? 4 : 5, // material name -> zone; -1 leaves it alone
    man: (part, m) => /Skin/.test(m) || (/Body/.test(part) && /LightBrown/.test(m)) ? 0 : /Head/.test(part) ? -1 : /White/.test(m) ? 2 : 1,
    woman: (part, m) => /Skin/.test(m) || /Body/.test(part) ? 0 : /Legs/.test(part) ? 1 : /Feet/.test(part) ? 2 : /Hair_Blond/.test(m) ? 3 : -1,
  }

  /** The mesh's own points to the rest pose in metres. */
  const measure = (source) => {
    source.updateMatrixWorld(true)
    const meshes = []
    source.traverse((o) => { if (o.isSkinnedMesh) meshes.push(o) })
    const raw = new Map(meshes.map((m) => [m, m.skeleton.bones[0].matrixWorld.clone().multiply(m.skeleton.boneInverses[0]).multiply(m.bindMatrix)]))
    const box = new T.Box3(), p = new T.Vector3()
    for (const m of meshes) for (let i = 0, a = m.geometry.attributes.position; i < a.count; i++) box.expandByPoint(p.fromBufferAttribute(a, i).applyMatrix4(raw.get(m)))
    const k = HEIGHT / (box.max.y - box.min.y)
    const fit = new T.Matrix4().makeScale(k, k, k).multiply(new T.Matrix4().makeTranslation(-(box.min.x + box.max.x) / 2, -box.min.y, 0))
    return { meshes, rest: new Map(meshes.map((m) => [m, fit.clone().multiply(raw.get(m))])) }
  }

  /** The mesh with each triangle cut in four, `times` over, its bone weights shared out. */
  const subdivide = (g, times) => {
    const P = g.attributes.position, S = g.attributes.skinIndex, W = g.attributes.skinWeight
    const points = [], bones = [], v = new T.Vector3()
    for (let i = 0; i < P.count; i++) {
      v.fromBufferAttribute(P, i); points.push([v.x, v.y, v.z])
      const w = new Map()
      for (let c = 0; c < 4; c++) { const a = W.getComponent(i, c); if (a > 0) w.set(S.getComponent(i, c), (w.get(S.getComponent(i, c)) ?? 0) + a) }
      bones.push(w)
    }
    let faces = g.index ? Array.from(g.index.array) : points.map((_, i) => i)
    for (let t = 0; t < times; t++) {
      const made = new Map(), next = []
      const mid = (a, b) => {
        const key = a < b ? a * 1e6 + b : b * 1e6 + a
        if (!made.has(key)) {
          made.set(key, points.length)
          points.push(points[a].map((x, i) => (x + points[b][i]) / 2))
          const w = new Map()
          for (const from of [bones[a], bones[b]]) for (const [j, x] of from) w.set(j, (w.get(j) ?? 0) + x / 2)
          bones.push(w)
        }
        return made.get(key)
      }
      for (let i = 0; i < faces.length; i += 3) {
        const [a, b, c] = faces.slice(i, i + 3), ab = mid(a, b), bc = mid(b, c), ca = mid(c, a)
        next.push(a, ab, ca, ab, b, bc, ca, bc, c, ab, bc, ca)
      }
      faces = next
    }
    return { points, bones, faces }
  }

  /** New geometry for each of a character's meshes, by mesh name. */
  const tailor = (source, kind) => {
    const { meshes, rest } = measure(source), made = new Map(), at = new Map()
    const work = meshes.map((mesh) => {
      const zone = ZONES[kind](mesh.name, mesh.material.name)
      const cut = zone >= 0 && kind === 'man' && !/Head|Feet/.test(mesh.name) ? 2 : 0
      const s = subdivide(mesh.geometry, cut)
      s.rest = s.points.map((q) => new T.Vector3(...q).applyMatrix4(rest.get(mesh)))
      return { mesh, zone, s }
    }).filter((w) => w.zone >= 0)
    const key = (p) => `${Math.round(p.x * 2500)},${Math.round(p.y * 2500)},${Math.round(p.z * 2500)}`
    const normals = () => { // one normal a place, across the meshes, so no seam shows
      at.clear()
      const a = new T.Vector3(), b = new T.Vector3()
      for (const { s } of work) for (let i = 0; i < s.faces.length; i += 3) {
        const [p, q, r] = [0, 1, 2].map((j) => s.rest[s.faces[i + j]])
        a.subVectors(q, p); b.subVectors(r, p); a.cross(b)
        for (const c of [p, q, r]) { const k = key(c); if (!at.has(k)) at.set(k, new T.Vector3()); at.get(k).add(a) }
      }
      for (const n of at.values()) n.normalize()
    }
    normals()
    if (kind === 'man') {
      for (const { mesh, zone, s } of work) if (zone === 0 && !/Head/.test(mesh.name) || /Feet/.test(mesh.name)) {
        s.moved = s.rest.map((p) => { const n = at.get(key(p)); return p.clone().addScaledVector(n, muscle(p, n)) })
      }
      for (const { s } of work) { s.plan = s.rest; s.rest = s.moved ?? s.rest }
      normals()
    }
    for (const { mesh, zone, s } of work) {
      const g = new T.BufferGeometry(), back = rest.get(mesh).clone().invert(), n = s.points.length
      const turn = new T.Matrix3().getNormalMatrix(back), p = new T.Vector3()
      const P = new Float32Array(n * 3), N = new Float32Array(n * 3), R = new Float32Array(n * 3), S = new Uint16Array(n * 4), W = new Float32Array(n * 4)
      for (let i = 0; i < n; i++) {
        p.copy(s.rest[i]).applyMatrix4(back).toArray(P, i * 3)
        p.copy(at.get(key(s.rest[i])) ?? new T.Vector3(0, 1, 0)).applyMatrix3(turn).normalize().toArray(N, i * 3)
        ;(s.plan ?? s.rest)[i].toArray(R, i * 3)
        const top = [...s.bones[i]].sort((a, b) => b[1] - a[1]).slice(0, 4), sum = top.reduce((t, [, w]) => t + w, 0) || 1
        top.forEach(([j, w], c) => { S[i * 4 + c] = j; W[i * 4 + c] = w / sum })
      }
      g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setAttribute('normal', new T.BufferAttribute(N, 3)); g.setAttribute('rest', new T.BufferAttribute(R, 3))
      g.setAttribute('skinIndex', new T.BufferAttribute(S, 4)); g.setAttribute('skinWeight', new T.BufferAttribute(W, 4)); g.setIndex(s.faces)
      made.set(mesh.name, { g, zone })
    }
    return made
  }

  /** Puts a tailored outfit on a posed copy of the character. */
  const wear = (model, outfit, kind) => model.traverse((mesh) => {
    const piece = mesh.isSkinnedMesh && outfit.get(mesh.name)
    if (!piece) return
    mesh.geometry = piece.g
    const m = mesh.material
    m.color.set('#ffffff')
    m.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 rest;\nvarying vec3 vRest;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = rest;')
      shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vRest;')
        .replace('#include <map_fragment>', `#include <map_fragment>\n{ const int zone = ${piece.zone};\n${PAINT[kind]}\n}`)
    }
    m.customProgramCacheKey = () => `gym-${kind}-${piece.zone}`
    m.needsUpdate = true
  })
  return { tailor, wear }
}

// Barbell lifts for the kit's characters. A lift sets where the hips, feet and grip are; the joints between are
// solved from the character's own bone lengths, so the hands stay on the bar and the feet on the floor.
function trainer(T) {
  const V = (x = 0, y = 0, z = 0) => new T.Vector3(x, y, z)
  const pitch = (a) => new T.Quaternion().setFromAxisAngle(V(1, 0, 0), a)
  const smooth = trainer.smooth = (x) => { const c = Math.min(1, Math.max(0, x)); return c * c * (3 - 2 * c) }
  const mix = trainer.mix = (a, b, u) => a + (b - a) * u

  /** The turn that takes direction `a` (its side `b`) to direction `c` (its side `d`). */
  const basis = (dir, side) => {
    const x = dir.clone().normalize(), y = side.clone().addScaledVector(x, -side.dot(x)).normalize()
    return new T.Matrix4().makeBasis(x, y, V().crossVectors(x, y))
  }
  const turn = (a, b, c, d) => new T.Quaternion().setFromRotationMatrix(basis(c, d).multiply(basis(a, b).transpose()))

  /** The middle joint of a limb from `a` to `c`, with parts `l1` and `l2` long, bent toward `pole`. */
  const bend = (a, c, l1, l2, pole) => {
    const line = V().subVectors(c, a), d = Math.min(line.length(), (l1 + l2) * 0.9995)
    line.normalize()
    const along = (l1 * l1 - l2 * l2 + d * d) / (2 * d), out = Math.sqrt(Math.max(0, l1 * l1 - along * along))
    const side = pole.clone().addScaledVector(line, -pole.dot(line)).normalize()
    return a.clone().addScaledVector(line, along).addScaledVector(side, out)
  }

  /** A character's bones at rest, in its own metres: facing +z, arms out. */
  const measure = (source) => {
    source.updateMatrixWorld(true)
    const inverse = source.matrixWorld.clone().invert(), at = {}, spin = {}, order = []
    source.traverse((o) => {
      if (!o.isBone && !/Armature/.test(o.name)) return
      const m = inverse.clone().multiply(o.matrixWorld), p = V(), q = new T.Quaternion(), s = V()
      m.decompose(p, q, s)
      at[o.name] = p; spin[o.name] = q; order.push([o.name, o.isBone ? o.parent.name : null, o.position.clone(), s.x])
    })
    const len = (a, b) => at[a].distanceTo(at[b])
    return { at, spin, order, thigh: len('UpperLegL', 'LowerLegL'), shin: len('LowerLegL', 'FootL'), upper: len('UpperArmL', 'LowerArmL'), fore: len('LowerArmL', 'WristL') }
  }

  const PALM = 0.075 // from the wrist to the middle of a closed hand
  const lifts = {
    /** u: 0 the bar on the floor, 1 standing tall. floor: the bar's height there. */
    deadlift(rest, u, floor) {
      const hip = rest.at.UpperLegL, shoulder = rest.at.UpperArmL, foot = rest.at.FootL
      const grip = 0.27, front = foot.z + mix(0.2, 0.15, u), reach = rest.upper + rest.fore + PALM
      const pose = (low, w) => {
        const lean = mix(1.13, 0, w), H = V(0, mix(low, hip.y - 0.004, w), mix(foot.z - 0.33, hip.z, w))
        const S = shoulder.clone().sub(V(0, hip.y, hip.z)).applyQuaternion(pitch(lean)).add(H)
        return { lean, H, bar: S.y - Math.sqrt(Math.max(0, reach * reach * 0.997 - (S.x - grip) ** 2 - (S.z - front) ** 2)) }
      }
      let a = 0.2, b = 0.9
      for (let i = 0; i < 24; i++) { const c = (a + b) / 2; if (pose(c, 0).bar > floor) b = c; else a = c }
      const p = pose(a, u)
      return { lean: p.lean, hips: p.H, bar: V(0, p.bar, front), stance: 0.15, toes: 0.15, knees: 0.2, grip, hand: V(0, -1, 0), palm: V(0, 0, -1), elbow: V(0, 0, -1), look: 0.3 }
    },
    /** out: how far each fist is thrown, 0 on guard to 1 on the bag, whose face is `reach` ahead. Left foot leads. */
    punch(rest, out, t, reach) {
      const hip = rest.at.UpperLegL, y = rest.at.UpperArmL.y, foot = rest.at.FootL, bounce = 0.012 * Math.sin(t * 9)
      const side = (s, u, lead) => ({
        at: V(s * mix(0.1, 0.035, u), y + mix(0.03, -0.03, u) + bounce * (1 - u), mix(lead, reach, u)),
        hand: V(mix(-s * 0.25, -s * 0.05, u), mix(1, 0, u), mix(0.35, 1, u)), palm: V(mix(-s, 0, u), mix(0, -1, u), mix(-0.2, 0, u)), elbow: V(s * 0.45, -1, -0.1),
      })
      return {
        lean: 0.14, twist: -0.4 + 0.95 * out.R - 0.2 * out.L, hips: V(0, hip.y - 0.075 + bounce, foot.z + 0.02 + 0.05 * out.R), look: 0.1, knees: 0.15,
        feet: { L: V(0.13, 0, 0.2), R: V(-0.15, 0, -0.2) }, toes: { L: -0.1, R: 0.75 }, sides: { L: side(1, out.L, 0.3), R: side(-1, out.R, 0.24) },
      }
    },
    /** u: 0 standing, 1 all the way down. The bar rides on the upper back. */
    squat(rest, u) {
      const hip = rest.at.UpperLegL, foot = rest.at.FootL, lean = mix(0.07, 0.62, u)
      const H = V(0, mix(hip.y - 0.012, 0.47, u), 0)
      const onBack = V(0, rest.at.UpperArmL.y + 0.0 - hip.y, -0.085 - hip.z).applyQuaternion(pitch(lean))
      H.z = foot.z + 0.04 - onBack.z // the bar stays over the middle of the foot
      const tilt = pitch(lean)
      return { lean, hips: H, bar: H.clone().add(onBack), stance: 0.19, toes: 0.35, knees: 0.5, grip: 0.36, hand: V(0, 1, -0.1).applyQuaternion(tilt), palm: V(0, 0.1, 1).applyQuaternion(tilt), elbow: V(0.25, -1, -0.5), look: 0.15 }
    },
  }

  /** Puts a character's bones in a lift's pose, standing `up` above its own floor. */
  const pose = (bones, rest, p, up = 0) => {
    const D = {}, P = {}
    const lean = pitch(p.lean)
    if (p.twist) lean.premultiply(new T.Quaternion().setFromAxisAngle(V(0, 1, 0), p.twist))
    const L = V(0, up, 0), Z = V(0, 0, 1)
    const set = { Body: lean, Neck: pitch(p.lean * (0.5 + p.look / 2)), Head: pitch(p.lean * p.look) }
    const middle = V(0, rest.at.UpperLegL.y, rest.at.UpperLegL.z)
    const body = rest.at.Body.clone().sub(middle).applyQuaternion(lean).add(p.hips).add(L)
    const world = (name) => rest.at[name].clone().sub(middle).applyQuaternion(lean).add(p.hips).add(L)
    for (const [e, s] of [['L', 1], ['R', -1]]) {
      const hip = world('UpperLeg' + e), foot = p.feet ? p.feet[e].clone().add(V(0, rest.at['Foot' + e].y + up, rest.at['Foot' + e].z)) : V(s * p.stance, rest.at['Foot' + e].y + up, rest.at['Foot' + e].z), out = V(s * p.knees, 0, 1)
      const knee = bend(hip, foot, rest.thigh, rest.shin, out), dir = (a, b) => V().subVectors(b, a)
      set['UpperLeg' + e] = turn(dir(rest.at['UpperLeg' + e], rest.at['LowerLeg' + e]), Z, dir(hip, knee), out)
      set['LowerLeg' + e] = turn(dir(rest.at['LowerLeg' + e], rest.at['Foot' + e]), Z, dir(knee, foot), out)
      set['Foot' + e] = new T.Quaternion().setFromAxisAngle(V(0, 1, 0), s * (p.toes[e] ?? p.toes))
      P['Foot' + e] = foot
      // the hand closes on the bar; the arm reaches for it
      const arm = p.sides?.[e], palm = arm?.palm ?? p.palm, hand = (arm?.hand ?? p.hand).clone().normalize(), shoulder = world('UpperArm' + e)
      const wrist = (arm ? arm.at.clone().add(L) : V(s * p.grip, p.bar.y + up, p.bar.z)).addScaledVector(hand, -PALM).addScaledVector(palm, -0.022)
      const elbow = bend(shoulder, wrist, rest.upper, rest.fore, arm?.elbow ?? V(s * p.elbow.x, p.elbow.y, p.elbow.z))
      const X = V(s, 0, 0), down = V(0, -1, 0)
      const fore = turn(X, down, dir(elbow, wrist), palm)
      set['UpperArm' + e] = turn(X, down, dir(shoulder, elbow), palm).slerp(new T.Quaternion().setFromUnitVectors(X, dir(shoulder, elbow).normalize()), 0.5)
      set['LowerArm' + e] = fore
      set['Wrist' + e] = turn(X, down, hand, palm)
    }
    P.Body = body
    for (const [name, parent, at, scale] of rest.order) {
      const bone = bones[name]
      if (!parent) { D[name] = new T.Quaternion(); continue }
      let d = set[name]
      if (!d) {
        d = D[parent].clone()
        const finger = name.match(/^(Index|Middle|Ring|Pinky|Thumb)(\d)([LR])$/)
        if (finger) { // the first part of a finger is inside the palm, which stays flat
          const thumb = finger[1] === 'Thumb'
          d.multiply(new T.Quaternion().setFromAxisAngle(thumb ? V(0, 1, 0) : V(0, 0, 1), (finger[3] === 'L' ? -1 : 1) * (thumb ? 0.3 : [0, 0.1, 1.25, 1.3, 0.4][finger[2]])))
        }
      }
      D[name] = d
      const above = D[parent].clone().multiply(rest.spin[parent]).invert()
      bone.quaternion.copy(above).multiply(d).multiply(rest.spin[name])
      if (P[name]) {
        // (Root, and what hangs from it, never turns)
        const over = rest.order.find((o) => o[0] === parent)
        bone.position.copy(P[name]).sub(rest.at[parent]).applyQuaternion(above).divideScalar(over[3])
      } else bone.position.copy(at)
    }
  }

  /** How far along a repetition is, `t` seconds in: 0 to 1 and back, with a rest at each end. */
  const rep = (t, wait, go, hold, back) => {
    const x = t % (wait + go + hold + back)
    return x < wait + go + hold ? smooth((x - wait) / go) : 1 - smooth((x - wait - go - hold) / back)
  }
  return { measure, lifts, pose, rep }
}
