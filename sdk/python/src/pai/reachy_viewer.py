"""Project the locally installed MJCF into a single in-memory viewer response."""

import json
import struct


def payload() -> bytes:
    # Never fetch or persist a model. The simulator owns dependency checks.
    from .reachy_body import model_path
    return _visuals(model_path())


def _visuals(path) -> bytes:
    import mujoco as mj
    import numpy as np

    model = mj.MjModel.from_xml_path(str(path))
    data = mj.MjData(model)
    mj.mj_forward(model, data)

    def transform(position, quaternion):
        return dict(position=position.tolist(), quaternion=quaternion[[1, 2, 3, 0]].tolist())

    # MJCF's visual group uses mesh-local vertices. The compiled geom pose
    # includes MuJoCo's mesh centring and inertia-axis rotation.
    chunks = []
    meshes = {}
    bodies = {}
    for i in range(model.ngeom):
        if model.geom_group[i] != 2:
            continue
        if model.geom_type[i] != mj.mjtGeom.mjGEOM_MESH:
            raise ValueError("Unsupported Reachy Mini visual geometry")
        body = int(model.geom_bodyid[i])
        name = model.body(body).name
        if not name:
            raise ValueError("Reachy Mini visual has no tracked body")
        if name not in bodies:
            bodies[name] = dict(**transform(data.xpos[body], data.xquat[body]), parts=[])
        mesh = int(model.geom_dataid[i])
        if mesh not in meshes:
            v, n = int(model.mesh_vertadr[mesh]), int(model.mesh_vertnum[mesh])
            f, count = int(model.mesh_faceadr[mesh]), int(model.mesh_facenum[mesh])
            start = int(model.mesh_normaladr[mesh])
            faces = model.mesh_face[f:f+count]
            if not np.array_equal(model.mesh_facenormal[f:f+count], faces):
                raise ValueError("Reachy Mini normals use a separate index")
            meshes[mesh] = dict(vertices=n, triangles=count, index=len(meshes))
            chunks.extend((model.mesh_vert[v:v+n].astype("<f4").tobytes(),
                           model.mesh_normal[start:start+n].astype("<f4").tobytes(),
                           faces.astype("<u4").tobytes()))
        material = int(model.geom_matid[i])
        rgba = model.mat_rgba[material] if material >= 0 else model.geom_rgba[i]
        bodies[name]["parts"].append(dict(mesh=meshes[mesh]["index"], rgba=rgba.tolist(),
                                          **transform(model.geom_pos[i], model.geom_quat[i])))
    eye = model.camera("eye_camera").id
    quat = np.empty(4)
    mj.mju_mat2Quat(quat, data.cam_xmat[eye])
    camera = dict(fovy=float(model.cam_fovy[eye]), **transform(data.cam_xpos[eye], quat))
    header = json.dumps(dict(meshes=list(meshes.values()), bodies=bodies, camera=camera),
                        allow_nan=False, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    return b"".join([struct.pack("<I", len(header)), header, *chunks])
