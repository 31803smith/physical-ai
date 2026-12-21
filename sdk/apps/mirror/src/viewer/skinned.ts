// A model's skinned parts drawn with materials of their own (the performance pass: three.js keeps one compiled program
// per material, and a material that a skinned part and a still part share is switched between its skinned and its
// plain program at each of them, every frame: in the lamp, 9 of its materials, some 650 switches a second, each one
// three.js working out the program again). The same for the shadow's depth material, which three.js shares among all.
// And see-through two-sided materials are drawn in one pass (onePass), for the same reason.
import * as THREE from 'three';

const SKIN_DEPTH = new THREE.MeshDepthMaterial();          // (the skinned parts' own, as three.js's shared one is for the rest)

/** Gives the skinned meshes under `root` their own copies of materials that unskinned meshes also use, and their own
    shadow depth material. Returns how many materials were copied. */
export function ownSkinned(root: THREE.Object3D): number {
  const plain = new Set<THREE.Material>();
  const skinned: THREE.SkinnedMesh[] = [];
  root.traverse((one) => {
    const mesh = one as THREE.Mesh;
    if (!mesh.isMesh) return;
    if ((mesh as THREE.SkinnedMesh).isSkinnedMesh) skinned.push(mesh as THREE.SkinnedMesh);
    else for (const material of ([] as THREE.Material[]).concat(mesh.material)) plain.add(material);
  });
  const copies = new Map<THREE.Material, THREE.Material>();
  const own = (material: THREE.Material) => {
    if (!plain.has(material)) return material;
    let copy = copies.get(material);
    if (!copy) { copy = material.clone(); copies.set(material, copy); }
    return copy;
  };
  for (const mesh of skinned) {
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(own) : own(mesh.material);
    if (!mesh.customDepthMaterial) mesh.customDepthMaterial = SKIN_DEPTH;
  }
  return copies.size;
}

/** Draws see-through, two-sided materials under `root` in one pass. three.js draws each in two, back then front, and
    marks it changed twice for that every frame, so its program is worked out again each time (the hotel's alarm clock
    glass: 600 times in 10 s). For thin glass and leaves, one pass looks the same. Returns how many were changed. */
export function onePass(root: THREE.Object3D): number {
  const seen = new Set<THREE.Material>();
  root.traverse((one) => {
    const mesh = one as THREE.Mesh;
    if (!mesh.isMesh) return;
    for (const material of ([] as THREE.Material[]).concat(mesh.material)) {
      if (material.transparent && material.side === THREE.DoubleSide && !material.forceSinglePass) {
        material.forceSinglePass = true;
        seen.add(material);
      }
    }
  });
  return seen.size;
}
