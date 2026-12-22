// Table and seat order is shared with scene.json and crowd/laughter.
// Six guests are animated by the simulator. Keep their chairs free here.
const cast = new Set([3, 4, 5, 7, 9, 11])

export async function makeCrowd(ctx, seats) {
  const T = ctx.THREE
  const { clone, characterModel } = ctx.kit
  // FILAMENT's mesh join for the SDK's CC0 Quaternius characters.
  const TOPS = {
      'casual-man': ['LightBrown'], 'business-man': ['Suit'], hoodie: ['Purple'], beach: ['LightBrown'], 'punk-man': ['Black'],
      'punk-woman': ['Pink'], 'casual-woman': ['White'], 'dress-woman': ['LimeGreen'],
  };
  /** A character's skinned parts joined into one mesh on one skeleton, each part's colour on its vertices (no model here has
      a texture): one draw a guest, not ten. `tops`, `skins` and `hairs` are the vertices that take the guest's own colours. */
  function joined(source, who) {
      const model = clone(source);
      model.updateMatrixWorld(true);
      const parts = [];
      model.traverse(node => { if (node instanceof T.SkinnedMesh)
          parts.push(node); });
      const skeleton = parts[0].skeleton;
      const bones = new Map(skeleton.bones.map((bone, i) => [bone.name, i]));
      const total = parts.reduce((n, mesh) => n + mesh.geometry.getAttribute('position').count, 0);
      const position = new Float32Array(total * 3), normal = new Float32Array(total * 3), colour = new Float32Array(total * 3);
      const skinIndex = new Uint16Array(total * 4), skinWeight = new Float32Array(total * 4);
      const index = [], tops = [], skins = [], hairs = [];
      const toFirst = new T.Matrix4(), turn = new T.Matrix3(), v = new T.Vector3();
      let at = 0;
      for (const mesh of parts) {
          const { geometry } = mesh, material = mesh.material;
          const P = geometry.getAttribute('position'), N = geometry.getAttribute('normal');
          const J = geometry.getAttribute('skinIndex'), W = geometry.getAttribute('skinWeight');
          // (each part is stored in its own box's units, undone in its own inverse bind matrices: brought to the first part's)
          const same = bones.get(mesh.skeleton.bones[0].name);
          toFirst.copy(skeleton.boneInverses[same]).invert().multiply(mesh.skeleton.boneInverses[0]);
          turn.getNormalMatrix(toFirst);
          if (TOPS[who]?.includes(material.name) && /Body|Dress|Legs/.test(`${mesh.name} ${mesh.parent?.name ?? ''}`))
              tops.push([at, at + P.count]);
          if (/^Skin/.test(material.name))
              skins.push([at, at + P.count]);
          if (/^(Hair|Eyebrows|Beard|Moustache)/.test(material.name))
              hairs.push([at, at + P.count]);
          for (let i = 0; i < P.count; i++) {
              v.fromBufferAttribute(P, i).applyMatrix4(toFirst).toArray(position, (at + i) * 3);
              v.fromBufferAttribute(N, i).applyMatrix3(turn).normalize().toArray(normal, (at + i) * 3);
              material.color.toArray(colour, (at + i) * 3);
              for (let k = 0; k < 4; k++) {
                  skinIndex[(at + i) * 4 + k] = bones.get(mesh.skeleton.bones[J.getComponent(i, k)].name);
                  skinWeight[(at + i) * 4 + k] = W.getComponent(i, k);
              }
          }
          const I = geometry.getIndex();
          for (let i = 0; i < (I ? I.count : P.count); i++)
              index.push(at + (I ? I.getX(i) : i));
          at += P.count;
      }
      const geometry = new T.BufferGeometry();
      geometry.setAttribute('position', new T.BufferAttribute(position, 3));
      geometry.setAttribute('normal', new T.BufferAttribute(normal, 3));
      geometry.setAttribute('skinIndex', new T.BufferAttribute(skinIndex, 4));
      geometry.setAttribute('skinWeight', new T.BufferAttribute(skinWeight, 4));
      geometry.setIndex(index);
      for (const mesh of parts)
          mesh.removeFromParent();
      const body = new T.SkinnedMesh(geometry);
      body.name = 'guest';
      body.bind(skeleton, new T.Matrix4());
      model.add(body);
      return { model, geometry, colour, tops, skins, hairs };
  }

  // Express rotations in the upright character's coordinates, independent
  // of the bone axes in each model. Keep the pelvis over the cushion.
  function seatGuest(model, seat, index) {
    model.updateMatrixWorld(true)
    const inverse = model.matrixWorld.clone().invert()
    const rest = node => {
      const p = new T.Vector3(), q = new T.Quaternion()
      inverse.clone().multiply(node.matrixWorld).decompose(p, q, new T.Vector3())
      return {p, q}
    }
    const angles = new T.Euler()
    const turn = (name, twist = 0) => {
      const node = model.getObjectByName(name)
      const pre = rest(node.parent).q.invert(), post = rest(node).q
      const delta = new T.Quaternion()
      const roll = new T.Quaternion().setFromAxisAngle(new T.Vector3(1, 0, 0), twist)
      return (x, y, z) => node.quaternion.copy(pre)
        .multiply(delta.setFromEuler(angles.set(x, y, z, 'XYZ'))).multiply(roll).multiply(post)
    }
    const hip = rest(model.getObjectByName('UpperLegL')).p
    const tall = .94 + .02 * (index % 5)
    model.position.set(seat.x, seat.y + .545 - hip.y * tall, seat.z)
    model.rotation.y = seat.yaw
    model.scale.multiplyScalar(tall)
    const arms = []
    for (const side of ['L', 'R']) {
      const sign = side === 'L' ? 1 : -1
      turn('UpperLeg' + side)(-1.52, 0, sign * .09)
      turn('LowerLeg' + side)(1.68, 0, 0)
      turn('Foot' + side)(-.16, 0, 0)
      arms.push({sign, upper: turn('UpperArm' + side, sign * (.38 + .06 * (index % 3))), elbow: turn('LowerArm' + side)})
    }
    const spine = turn('Abdomen'), head = turn('Head'), neck = turn('Neck')
    const toStage = Math.atan2(-.42 - seat.x, -.1 - seat.z) - seat.yaw
    const gaze = Math.atan2(Math.sin(toStage), Math.cos(toStage))
    const phase = index * 2.4
    // One guest checks a notification on the table. Turn from the lamp
    // toward the actual screen rather than turning with the torso.
    const toPhone = Math.atan2(1.46 - seat.x, -.55 - seat.z) - seat.yaw
    const phoneYaw = Math.atan2(Math.sin(toPhone), Math.cos(toPhone))
    return (t, mood, laugh, groan, glance) => {
      const breath = .014 * Math.sin(t * 1.9 + phase)
      const shake = laugh * Math.sin(19 * t + phase)
      const lean = .06 + .025 * (index % 4) + breath + .10 * mood - .16 * laugh
      const attention = T.MathUtils.lerp(gaze, phoneYaw, glance)
      spine(lean + .045 * shake + .10 * glance, attention * .26, .024 * Math.sin(phase))
      neck(-lean - .09 + .28 * glance, attention * .30, 0)
      head(-.14 * laugh + .075 * shake + .20 * groan + .55 * glance, attention * .44 +
        Math.sin(t * 1.3 + phase) * (.04 + .21 * groan), .055 * Math.sin(t * .8 + phase))
      for (const {sign, upper, elbow} of arms) {
        upper(-.24 - .14 * laugh, 0, sign * (-1.49 + .04 * shake))
        elbow(0, -sign * (.72 + .10 * (index % 3) + .57 * laugh), 0)
      }
    }
  }

  const root = new T.Group()
  root.name = 'audience'
  const types = Object.keys(TOPS)
  const shirts = ['#b76c44','#4a8988','#805483','#5067a2','#b88556','#ce5653','#80a498']
  const skin = ['#f4c9a0','#ad6b49','#8c503b','#edaf89','#e4b290']
  const hair = ['#38201b','#231d1c','#97633b','#563429','#33271f']
  const cache = new Map(), audience = []
  const material = new T.MeshStandardMaterial({vertexColors:true, roughness:.86})
  for (const seat of seats) {
    const index = 5 * seat.table + seat.index
    if (cast.has(index)) continue
    const party = seat.table === 2
    const type = party ? ['dress-woman','casual-woman','punk-woman'][index % 3] : types[(index * 3) % types.length]
    if (!cache.has(type)) cache.set(type, joined(await characterModel(type), type))
    const kind = cache.get(type)
    const model = clone(kind.model)
    const mesh = model.getObjectByName('guest')
    const geometry = new T.BufferGeometry()
    for (const key of ['position','normal','skinIndex','skinWeight'])
      geometry.setAttribute(key, kind.geometry.getAttribute(key))
    geometry.setIndex(kind.geometry.getIndex())
    const colours = kind.colour.slice()
    const shirt = party ? ['#d2688c','#f8a1b1','#b94f79'][index % 3] : shirts[index % shirts.length]
    for (const [ranges, colour] of [[kind.tops,shirt],[kind.skins,skin[index % 5]],[kind.hairs,hair[(index * 3) % 5]]]) {
      const tint = new T.Color(colour)
      for (const [start,end] of ranges)
        for (let i=start; i<end; i++) tint.toArray(colours, i*3)
    }
    geometry.setAttribute('color',new T.BufferAttribute(colours,3))
    mesh.geometry = geometry
    mesh.material = material
    mesh.frustumCulled = false
    mesh.raycast = () => {}
    model.name = 'seat-' + index
    const pose = seatGuest(model, seat, index)
    pose(0, .4, 0, 0, 0)
    audience.push({pose,index,mesh,age:Infinity,length:1,level:0})
    root.add(model)
  }
  // Kit films the set from the front edge of table two. The lens faces
  // the mic. A tiny portrait screen lights the table on the other side.
  const tripod = new T.Group()
  tripod.name = 'phone'
  tripod.position.set(1.23, -.43, .01)
  tripod.rotation.y = Math.atan2(-.42 - 1.23, -.1 - .01)
  root.add(tripod)
  const dark = new T.MeshStandardMaterial({color:0x191725,roughness:.35})
  const display = new T.MeshBasicMaterial({color:0x829ec9})
  const tally = new T.MeshBasicMaterial({color:0xff2310})
  const piece = (mat, w, h, d, x, y, z) => {
    const mesh = new T.Mesh(new T.BoxGeometry(w,h,d),mat)
    mesh.position.set(x,y,z)
    tripod.add(mesh)
    return mesh
  }
  piece(dark,.11,.009,.08,0,.005,0)
  piece(dark,.011,.225,.011,0,.12,0)
  piece(dark,.079,.157,.012,0,.29,0)
  piece(display,.069,.142,.001,0,.29,-.0065)
  piece(dark,.028,.028,.005,.019,.343,.008)
  const recording = piece(tally,.012,.012,.003,-.018,.346,.007)
  // A second phone lies face up by seat 6, separate from Kit’s tripod.
  const handset = new T.Mesh(new T.BoxGeometry(.078,.009,.148), dark)
  handset.position.set(1.46,-.425,-.55)
  handset.rotation.y = Math.atan2(1.77 - 1.46, -.906 - (-.55))
  const screen = new T.Mesh(new T.BoxGeometry(.069,.001,.136), new T.MeshBasicMaterial())
  screen.position.y = .005
  handset.add(screen)
  root.add(handset)
  let notification = false, glance = 0
  ctx.kit.decor(root)
  let mood = .4, previous = -Infinity, low = false
  return {
    root, topics:['crowd/mood','crowd/laughter'],
    onTopic(topic, message) {
      if (topic === 'crowd/mood' && Number.isFinite(message?.level)) {
        mood = message.level
        // Use the recorded clock so seeking back replays the same glances.
        const t = message.t
        notification = (t >= 17 && t < 21) || (t >= 147 && t < 151)
      }
      if (topic !== 'crowd/laughter' || !message) return
      if (message.reset) {
        for (const guest of audience) guest.age = Infinity
        previous = -Infinity
        return
      }
      if (!Array.isArray(message.guests)) return
      const age = Math.max(0, message.age_s ?? 0)
      previous = -Infinity
      for (const guest of audience) {
        if (!message.guests.includes(guest.index)) continue
        guest.age = age - .035 * (guest.index % 5)
        guest.length = Math.max(.2, message.duration_s)
        guest.level = message.level * (message.kind === 'groan' ? -1 : 1)
      }
    },
    quality(level) { low = level === 'low' },
    update(t, dt) {
      glance = T.MathUtils.damp(glance, notification ? 1 : 0, 6, dt)
      screen.material.color.setRGB(.006 + glance * .25, .01 + glance, .016 + glance * 2)
      recording.visible = t % 1.8 < 1.3
      for (const guest of audience) guest.age += dt
      if (low && t >= previous && t - previous < 1/24) return
      previous = t
      for (const guest of audience) {
        const f = T.MathUtils.clamp(guest.age / guest.length, 0, 1)
        const amount = Math.sin(Math.PI * f) * guest.level
        guest.pose(t, mood, Math.max(0, amount), Math.max(0, -amount),
          guest.index === 6 ? glance * (1 - Math.abs(amount)) : 0)
      }
    },
    dispose() {
      for (const {mesh} of audience) mesh.skeleton.dispose()
      for (const entry of cache.values()) entry.model.getObjectByName('guest').skeleton.dispose()
    }
  }
}
