// The simulator owns the kinematics, including the six passive links. Every
// reported transform is absolute in the same base frame, never parent-local.
import * as T from 'three';

export const reachy = typeof location !== 'undefined' && new URLSearchParams(location.search).get('kind') === 'reachy-mini';
export const motors = ['yaw_body', 'stewart_1', 'stewart_2', 'stewart_3', 'stewart_4', 'stewart_5', 'stewart_6', 'right_antenna', 'left_antenna'];

export type Transform = { position: number[]; quaternion: number[] };
export type Frames = { poses?: (Transform & { id: string })[]; camera?: Transform; mount?: Transform };
type Header = {
  meshes: { vertices: number; triangles: number }[];
  bodies: Record<string, Transform & { parts: (Transform & { mesh: number; rgba: number[] })[] }>;
  camera: Transform & { fovy: number };
};

function place(node: T.Object3D, pose?: Transform) {
  if (!pose || pose.position?.length !== 3 || pose.quaternion?.length !== 4 ||
      !pose.position.every(Number.isFinite) || !pose.quaternion.every(Number.isFinite)) return;
  node.position.fromArray(pose.position);
  node.quaternion.fromArray(pose.quaternion).normalize();
}

export async function localReachy() {
  const message = 'Reachy Mini needs Python 3.11 to 3.13. The lamp works on Python 3.10 to 3.13. Python 3.14 supports the lamp without physics. Install Reachy support with python -m pip install "physical-ai-sdk[reachy]" in its environment and reopen the room.';
  if (!['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)) throw new Error(message);
  const response = await fetch('/reachy-mini.bin', { cache: 'no-store' });
  if (!response.ok) throw new Error(message);
  const buffer = await response.arrayBuffer();
  if (buffer.byteLength < 4 || new DataView(buffer).getUint32(0, true) > buffer.byteLength - 4) throw new Error(message);
  return new ReachyModel(buffer);
}

export class ReachyModel {
  readonly root = new T.Group();
  readonly eye = new T.Object3D();
  readonly fovy: number;
  private readonly bodies = new Map<string, T.Group>();

  constructor(buffer: ArrayBuffer) {
    // u32 JSON length, four-byte aligned JSON, then positions, normals and
    // triangle indices for each unique mesh. One copy for all its instances.
    const size = new DataView(buffer).getUint32(0, true);
    const model: Header = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, size)));
    let offset = 4 + size;
    const meshes = model.meshes.map(({vertices, triangles}) => {
      const geometry = new T.BufferGeometry();
      for (const key of ['position', 'normal']) {
        geometry.setAttribute(key, new T.BufferAttribute(new Float32Array(buffer, offset, vertices * 3), 3));
        offset += vertices * 12;
      }
      geometry.setIndex(new T.BufferAttribute(new Uint32Array(buffer, offset, triangles * 3), 1));
      offset += triangles * 12;
      return geometry;
    });
    // Robot forward/left/up (+X,+Y,+Z) to room (-Z,-X,+Y), then mount.
    const base = new T.Group();
    base.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(
      new T.Vector3(0,0,-1), new T.Vector3(-1,0,0), new T.Vector3(0,1,0)));
    this.root.name = 'reachy-mini';
    this.root.add(base);
    this.root.visible = false; // Wait for the actual mount, including on replay.
    this.fovy = model.camera.fovy;
    place(this.eye, model.camera);
    base.add(this.eye);
    const materials = new Map<string, T.MeshStandardMaterial>();
    for (const [name, body] of Object.entries(model.bodies)) {
      const node = new T.Group();
      node.name = name;
      place(node, body);
      this.bodies.set(name, node);
      base.add(node);
      for (const part of body.parts) {
        const key = part.rgba.join(',');
        let material = materials.get(key);
        if (!material) {
          const [r,g,b,opacity] = part.rgba;
          material = new T.MeshStandardMaterial({
            color: new T.Color().setRGB(r,g,b,T.SRGBColorSpace), roughness: .52,
            transparent: opacity < 1, opacity, depthWrite: opacity === 1,
          });
          materials.set(key, material);
        }
        const mesh = new T.Mesh(meshes[part.mesh], material);
        mesh.castShadow = mesh.receiveShadow = true;
        place(mesh, part);
        node.add(mesh);
      }
    }
  }

  update(sample: Frames) {
    if (sample.mount) {
      place(this.root, sample.mount);
      this.root.visible = true;
    }
    for (const pose of sample.poses ?? []) {
      const node = this.bodies.get(pose.id);
      if (node) place(node, pose);
    }
    place(this.eye, sample.camera);
  }

  look(camera: T.PerspectiveCamera) {
    this.eye.getWorldPosition(camera.position);
    this.eye.getWorldQuaternion(camera.quaternion);
  }
}
