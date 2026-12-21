"""Advisory placement checks using the same Y-up MuJoCo geometry as local practice."""
from itertools import product

from .testing import JOINT_NAMES, PRODUCT_REACH


def placement_warnings(world):
    if not world or not world.get("loose"):
        return []
    from .dj_physics import _model, mj, np

    model = _model(world, {name: (n, n) for name, n in zip(JOINT_NAMES, PRODUCT_REACH)})
    data = mj.MjData(model)
    links = [model.body(name).geomadr[0] for name in JOINT_NAMES]
    base = model.body("lamp").geomadr[0]
    mj.mj_forward(model, data)
    pending = {}
    warnings = []

    def gap(obj, link):
        return mj.mj_geomDistance(model, data, obj, link, .050, None)

    for body in world["loose"]:
        name = body["id"]
        geom = model.geom(name).id
        distance = min(gap(geom, link) for link in [base, *links])
        if distance < -.0001:
            warnings.append(f"{name} starts inside the lamp by {-distance * 1000:.1f} mm. "
                            "Move it clear of the base and arm or reduce its height.")
        else:
            pending[name] = geom

    # Sample only joint poses, never integrate gravity or run a program. A
    # near miss within 20 mm is inconclusive between poses. Obstacles and
    # trajectory dynamics still matter, so never promise contact.
    axes = []
    for name in JOINT_NAMES:
        joint = model.joint(name)
        axes.append((joint.qposadr[0], np.linspace(*joint.range, 3 if name.startswith("head") else 5)))
    for pose in product(*(values for _, values in axes)):
        if not pending:
            break
        for (index, _), value in zip(axes, pose):
            data.qpos[index] = value
        mj.mj_fwdPosition(model, data)
        for name, geom in list(pending.items()):
            if any(gap(geom, link) <= .020 for link in links):
                del pending[name]
    for name in pending:
        warnings.append(f"{name} appears out of reach in sampled arm poses. "
                        "If contact is intended, move it closer and verify world/contact in practice.")
    return warnings
