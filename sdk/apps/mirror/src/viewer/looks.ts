// How each of the sim's people looks: by their scene `appearance` (ben, kim, ana, elder, young), one of the CC0
// characters (BODIES, below) with their top in their scene colour, so a room's people read as different people and a
// party is not clones. A person with no appearance gets one from their id, the same each time. If a character can't
// load, Mirror's person (person.glb) stands in, as before: their shirt in their colour, their appearance as skin tone,
// hair (colour and length) and build (LOOKS).
import * as T from 'three';

export interface Look { skin: string; hair: string; long: boolean; height: number; width: number }

const LOOKS: Record<string, Look> = {
  ben: { skin: '#ffffff', hair: '#2a1d14', long: false, height: 1, width: 1 },
  kim: { skin: '#f4dccb', hair: '#141010', long: true, height: 0.94, width: 0.9 },
  ana: { skin: '#b98264', hair: '#3b2416', long: true, height: 0.95, width: 0.9 },
  elder: { skin: '#f1ded2', hair: '#c9c6c0', long: false, height: 0.96, width: 1.03 },
  young: { skin: '#e9c3a4', hair: '#7a5230', long: false, height: 0.9, width: 0.9 },
};
const SKINS = ['#ffffff', '#f1d3bd', '#d2a07f', '#a8714f', '#7d5038'];
const HAIRS = ['#1a1412', '#3b2416', '#6e4a2a', '#a8763f', '#2a1d14'];

export function lookOf(id: string, appearance?: string): Look {
  if (appearance && LOOKS[appearance]) return LOOKS[appearance];
  let h = 7;
  for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return {
    skin: SKINS[h % SKINS.length], hair: HAIRS[(h >> 3) % HAIRS.length], long: ((h >> 6) & 1) === 1,
    height: 0.93 + ((h >> 7) % 8) * 0.01, width: 0.9 + ((h >> 10) % 7) * 0.02,
  };
}

/** Dyes a material: its texture's light and shade, in another colour. `upper` (clothes): only above the waist, so the
 * shirt takes the colour and the jeans stay. */
function dye(material: T.MeshStandardMaterial, colour: string, gain: number, upper: boolean) {
  const uniforms = { dye: { value: new T.Color(colour) }, gain: { value: gain } };
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, uniforms);
    if (upper) shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float upper;\nvarying float vUpper;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvUpper = upper;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nuniform vec3 dye;\nuniform float gain;\n${upper ? 'varying float vUpper;' : ''}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        float lum = dot(diffuseColor.rgb, vec3(.299, .587, .114));
        diffuseColor.rgb = mix(diffuseColor.rgb, dye * clamp(lum * gain, 0., 1.25), ${upper ? 'smoothstep(.45, .55, vUpper)' : '1.'});`);
  };
  material.customProgramCacheKey = () => `dye-${upper}`;
}

/** Marks a clothes mesh's vertices above the waist (in its rest pose), once for the shared geometry. */
function markUpper(geometry: T.BufferGeometry) {
  if (geometry.getAttribute('upper')) return;
  const position = geometry.getAttribute('position');
  geometry.computeBoundingBox();
  const { min, max } = geometry.boundingBox!;
  const upper = new Float32Array(position.count);
  for (let i = 0; i < position.count; i++) upper[i] = (position.getY(i) - min.y) / (max.y - min.y || 1) > WAIST ? 1 : 0;
  geometry.setAttribute('upper', new T.BufferAttribute(upper, 1));
}
const WAIST = 0.52;   // (of the clothes' height, from the ankles)

/** Dresses a person's model, before it is placed (its materials already its own clones). Returns the meshes it adds. */
export function dress(model: T.Group, look: Look, colour?: string): T.Mesh[] {
  model.traverse(node => {
    if (!(node instanceof T.Mesh)) return;
    const material = node.material as T.MeshStandardMaterial;
    if (/suit|shirt|dress/i.test(material.name) && colour) {
      markUpper(node.geometry);
      dye(material, colour, 3.2, true);
    } else if (/short|hair/i.test(material.name)) dye(material, look.hair, 2.6, false);
    else if (/^body$/i.test(material.name)) material.color.set(look.skin);
  });
  const added: T.Mesh[] = [];
  const head = model.getObjectByName('head');
  if (look.long && head) {
    // Long hair: a soft bob round the back and sides of the head, to the shoulders, open at the face; on the head bone.
    const open = 1.0;   // (half the face's opening, in radians round the head)
    const hair = new T.Mesh(
      new T.SphereGeometry(1, 28, 18, Math.PI / 2 + open, Math.PI * 2 - open * 2, 0, Math.PI * 0.8),
      new T.MeshStandardMaterial({ color: look.hair, roughness: 0.8, side: T.DoubleSide, name: 'long-hair' }),
    );
    model.updateMatrixWorld(true);
    hair.position.copy(head.getWorldPosition(new T.Vector3())).add(new T.Vector3(0, HAIR.y, HAIR.z));
    hair.scale.set(HAIR.rx, HAIR.ry, HAIR.rz);
    model.add(hair);
    head.attach(hair);
    added.push(hair);
  }
  model.scale.set(look.width, look.height, look.width);
  return added;
}
const HAIR = { y: 0.06, z: -0.018, rx: 0.09, ry: 0.15, rz: 0.094 };   // (from the head bone, the model facing +z)

// The CC0 characters (public/mirror/people; their licences in LICENSES.md there), posed by retarget.ts from Mirror's
// person: a body for each appearance, and for a person with none one picked by their id, the same each time.
/** A character: its file, its top (the part's mesh and material, recoloured to the person's colour; their own skin, hair
 * and trousers stay), its height against a grown man's or woman's of its build, and how slim it is (1: as built). */
export interface Body { file: string; top: [part: RegExp, material: string][]; height: number; slim: number }
export const BODIES: Record<string, Body> = {
  'casual-man': { file: 'casual-man', top: [[/Body/, 'LightBrown']], height: 1, slim: 1 },
  'business-man': { file: 'business-man', top: [[/Body/, 'Suit']], height: 1, slim: 1 },
  hoodie: { file: 'hoodie', top: [[/Body/, 'Purple']], height: 1, slim: 1 },
  beach: { file: 'beach', top: [[/Body/, 'LightBrown']], height: 1, slim: 1 },
  'punk-man': { file: 'punk-man', top: [[/Body/, 'Black']], height: 1, slim: 1 },
  'punk-woman': { file: 'punk-woman', top: [[/Body/, 'Pink']], height: 1, slim: 1 },
  'casual-woman': { file: 'casual-woman', top: [[/Body/, 'White']], height: 1, slim: 1 },
  'dress-woman': { file: 'dress-woman', top: [[/Body|Legs/, 'LimeGreen']], height: 1, slim: 1 },
};
const BODY_OF: Record<string, Body> = {
  ben: BODIES['casual-man'], kim: BODIES['casual-woman'], ana: BODIES['dress-woman'],
  elder: { ...BODIES['business-man'], height: 0.97 },
  young: { ...BODIES.hoodie, height: 0.86, slim: 0.9 },
};
const ANY = Object.values(BODIES);

/** A person's body: their appearance's, else one from their id, the next one along if another person here (`taken`:
 * their files) has it, so a party of people with no appearance is not clones (while there are bodies enough). */
export function bodyOf(id: string, appearance?: string, taken: Set<string> = new Set()): Body {
  if (appearance && BODY_OF[appearance]) return BODY_OF[appearance];
  let h = 7;
  for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  let i = h % ANY.length;
  for (let n = 0; n < ANY.length && taken.has(ANY[i].file); n++) i = (i + 1) % ANY.length;
  return { ...ANY[i], height: 0.97 + ((h >> 5) % 7) * 0.01 };
}

/** The bodies of a place's people, in the scene's order: those with an appearance first, then the rest, each another. */
export function castOf(people: { id: string; appearance?: string }[]): Map<string, Body> {
  const cast = new Map<string, Body>(), taken = new Set<string>();
  for (const person of [...people.filter(p => p.appearance && BODY_OF[p.appearance]), ...people]) {
    if (cast.has(person.id)) continue;
    const body = bodyOf(person.id, person.appearance, taken);
    cast.set(person.id, body);
    taken.add(body.file);
  }
  return cast;
}

/** Dresses a character (its materials already its own clones): its top in the person's colour. */
export function wear(model: T.Object3D, body: Body, colour?: string) {
  if (!colour) return;
  model.traverse(node => {
    if (!(node instanceof T.Mesh)) return;
    const material = node.material as T.MeshStandardMaterial;
    const part = `${node.name} ${node.parent?.name ?? ''}`;
    if (body.top.some(([mesh, name]) => mesh.test(part) && material.name === name)) material.color.set(colour);
  });
}
