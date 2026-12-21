"""The CLI, authoring guide and the browser helpers use the same palette."""
from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path

# Default dimensions, colour, extra settings and the author-facing catalogue.
PARTS = {
    "counter": ([2.6, .75, 1.2], "#275d59", {"top": "#b77d56"}, "Panelled service counter with a thick wooden worktop."),
    "shelf": ([1.2, 1.6, .32], "#9c643c", {"rows": 4}, "Open bookcase with evenly spaced boards, 2 to 12 rows."),
    "table": ([1.4, .75, .85], "#ab744e", {}, "Four slender legs and a rounded tabletop."),
    "chair": ([.48, .88, .48], "#427873", {}, "Dining chair with an upright back, facing +Z."),
    "sign": ([1.15, .3, .04], "#17483f", {"text": "Welcome", "ink": "#fff1c6"}, "Framed lettering facing +Z, up to 48 characters."),
    "plant": ([.68, 1.2, .68], "#bd5f3b", {}, "Leafy stems in a coloured clay pot."),
    "pendant": ([.32, .7, .32], "#214c53", {"power": 1.5}, "Hanging shade and warm bulb. Power ranges from 0 to 5."),
    "lamp-spot": ([.38, .006, .34], "#365258", {}, "Thin mat under the existing robot at its fixed mount [-0.42,0,-0.1]."),
    "bell": ([.2, .135, .2], "#ffb52e", {"topic": "desk/bell"}, "Brass service bell. The button dips on {pressed:true}."),
    "desk": ([1.6, .75, .8], "#9c6946", {"body": "#35414a"}, "Writing surface with a three-drawer pedestal."),
    "monitor": ([.62, .46, .23], "#193349", {"text": "Ready", "glow": 1.6}, "Widescreen display on a silver foot."),
    "keyboard": ([.46, .025, .12], "#ffffff", {}, "Low keyboard and mouse."),
    "mug": ([.11, .095, .086], "#e8cb89", {"coffee": True}, "Glazed cup with handle, optionally filled."),
    "ceiling-panel": ([.64, .025, 1.24], "#fff8ee", {"glow": 3.2}, "Recessed luminous ceiling rectangle."),
    "window": ([1.65, 1.4, .09], "#f9f2db", {"panes": 3, "seed": 1}, "Framed city view with mullions."),
    "skyline": ([3, 1.5, .01], "#ffffff", {"seed": 1}, "Distant towers in a hazy sky."),
    "door": ([.95, 2.1, .1], "#38595e", {}, "Framed door with a brass knob."),
    "sofa": ([2, .88, .9], "#698792", {"seats": 3}, "Upholstered sofa with cushions and arms."),
    "bed": ([1.55, .94, 2.05], "#5a8498", {}, "Made bed with pillows and a folded duvet."),
    "rug": ([2, .016, 1.4], "#985548", {"trim": "#ffdfac"}, "Woven rectangle with a contrasting inset."),
    "row": ([1, .22, .2], "#476567", {"seed": 1}, "Uneven row of small packages for a shelf."),
    "panel": ([.72, .19, .025], "#173542", {"ink": "#ffeba4", "text": "Open", "topic": "display/status"},
              "Live sign showing message.text or message.state on its topic."),
    "footprint": ([.38, .002, .38], "#181421", {"opacity": .4, "round": True}, "Soft contact shadow under a prop."),
    "glass": ([.8, .5, .012], "#d4eeee", {"opacity": .28}, "Transparent pane for screens or cabinets."),
    "boards": ([1, .04, .6], "#ab7545", {"plank": True}, "Section of wooden planks or vinyl tile."),
    "plaster": ([1, 1, .06], "#f8e9d4", {}, "Textured section of wall."),
    "tiled": ([1, .04, 1], "#ffffff", {"finish": "oak"}, "Tiled surface with grain and relief."),
    "box": ([.3, .3, .3], "#dcac71", {}, "Solid rectangular block for custom furniture or props."),
    "sphere": ([.2, .2, .2], "#d8764a", {}, "Smooth ball or ellipsoid, sized by diameter."),
    "cylinder": ([.2, .25, .2], "#48788a", {}, "Vertical drum, tin or column."),
    "model": ([1, 1, 1], "#ffffff", {"file": None}, "Local self-contained .glb, fitted to size. White preserves its colours."),
}

# The same frame and full extents drive the drawing and the static geometry.
# Never infer the origin from the current robot, camera or a furniture item.
FRAME = {"units": "m", "origin": "room-centre-at-y-zero", "axes": ["right", "up", "toward-front"],
         "handedness": "right", "anchor": "bottom-centre", "turn": "degrees-about-positive-y"}
COLLISIONS = {"sphere": "sphere", "cylinder": "cylinder", "model": "mesh",
              "bell": "cylinder", "plant": "cylinder", "pendant": "cylinder",
              "skyline": "none", "footprint": "none", "lamp-spot": "none", "rug": "none"}
SHAPES = ("box", "cylinder", "sphere", "mesh", "none")
SHELL_SOLIDS = {"floor": {"shape": "box", "thickness": .04},
                "walls": {"shape": "box", "thickness": .06, "sides": ["back", "left", "right"]}}

# Each numeric descriptor is [minimum, maximum, default]. Both the CLI and
# the cleaner consume this data. Position and size use XYZ triples.
LIMITS = {"lamp-spot": 1, "pendant": 8, "model": 16, "sign": 32, "panel": 24, "window": 12,
          "skyline": 12, "monitor": 16}
RANGES = {"rows": (2, 12), "power": (0, 5), "panes": (1, 8), "seed": (0, 9999),
          "seats": (1, 6), "glow": (0, 6), "opacity": (0, 1)}
FINISHES = ("oak", "carpet", "plaster", "tiles", "planks", "fabric")
SHELL = {
    "floor": {"width": [2, 30, 6], "depth": [2, 30, 4], "y": [-3, 0, -.75]},
    "walls": {"height": [2, 12, 3]}, "light": {"intensity": [.1, 8, 2]},
    "view": {"back": [.6, 5, 1.9], "up": [-1, 3, .24]},
}
MOUNT = [-.42, 0, -.1]


def palette():
    parts = {}
    for name, (size, color, extra, description) in PARTS.items():
        numbers = {k: [*RANGES[k], v] for k, v in extra.items() if k in RANGES}
        numbers["turn"] = [-360, 360, 0]
        numbers["size"] = [[.001, 30, v] for v in size]
        numbers["position"] = ([[v, v, v] for v in MOUNT] if name == "lamp-spot"
                               else [[-30, 30, 0] for _ in range(3)])
        settings = {key: v for key, v in extra.items() if key not in numbers}
        method = name.split("-")[0] + "".join(word.title() for word in name.split("-")[1:])
        parts[name] = dict(method=method, collision=COLLISIONS.get(name, "box"), description=description, numbers=numbers, color=color, settings=settings,
                           limit=LIMITS.get(name, 160))
    return dict(frame=FRAME, loose_mass_kg=[.005, 5, .15], collisions=SHAPES, shell_collision=SHELL_SOLIDS,
                parts=parts, shell=SHELL, sky=dict(top="#435689", horizon="#ffc294", down=[1.15, 1.65, 1.43]),
                finishes=FINISHES, max_parts=160)


def guide():
    data = palette()
    lines = ["Numbers use [minimum,maximum,default]. Position defaults to [0,0,0] within ±30 m",
             "except the fixed lamp spot. Size limits are 0.001 to 30 m per axis.",
             "Give a loose piece an id and mass in kg [0.005,5,0.15]. Omit mass for fixed pieces.",
             'kit.sky({top:"#435689", horizon:"#ffc294", down:1.43}) draws an outdoor gradient beyond the scene. '
             'Use down [1.15,1.65,1.43] radians from vertical. Remove opaque walls and ceilings in front of the sky.',
             "Turn uses [-360,360,0]. Finishes include " + ", ".join(FINISHES) + "."]
    for group, fields in data["shell"].items():
        lines.append("- **" + group + "** " + ", ".join(f"{k}={v}" for k, v in fields.items()))
    for name, meta in data["parts"].items():
        opts = dict(collision=meta["collision"], size=[a[2] for a in meta["numbers"]["size"]], color=meta["color"], **meta["settings"])
        opts.update({k: v for k, v in meta["numbers"].items() if k not in ("size", "turn", "position")})
        if name == "model":
            opts["file"] = "prop.glb"
        settings = ", ".join(f"{k}={json.dumps(v, separators=(',', ':'))}" for k, v in opts.items())
        limit = f" Limit {meta['limit']}." if meta["limit"] < 160 else ""
        kind = "visual only" if meta["collision"] == "none" else "solid " + meta["collision"]
        method = name.split("-")[0] + "".join(word.title() for word in name.split("-")[1:])
        lines.append(f"- **kit.{method}** ({kind}) — {meta['description']} `{settings}`{limit}")
    return "\n".join(lines)


def register(commands):
    cmd = commands.add_parser("parts", help="list kit parts, limits and defaults",
                              description="Run pai env parts to browse the building kit. Use pai env parts --json for every setting, range and default.")
    cmd.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print the kit as JSON")
    cmd.set_defaults(run=lambda args: print(json.dumps(palette()) if args.json else guide()) or 0)


def starter_world():
    """A saved export keeps new usable offline even before the first render."""
    solids = []
    for name, position, size in (
        ("floor", [0, -.77, 0], [6, .04, 4]), ("back", [0, .75, -2.03], [6, 3, .06]),
        ("left", [-3.03, .75, 0], [.06, 3, 4]), ("right", [3.03, .75, 0], [.06, 3, 4]),
        ("counter", [0, -.375, 0], None), ("bell", [.08, .0675, .1], None),
        ("ledger", [.45, .0125, -.08], [.24, .025, .31]), ("welcome", [-.86, .0525, .22], [.33, .105, .04]),
        ("sign", [-.90, .62, -1.96], None), ("window", [.99, .73, -1.94], None),
        ("pendant", [-1.17, 1.55, -.65], None), ("plant", [.67, -.15, -1.51], None),
    ):
        solids.append(dict(id=name, shape=COLLISIONS.get(name, "box"), position=position,
                           size=size or PARTS[name][0], quaternion=[0, 0, 0, 1]))
    cup = dict(id="cup", shape="cylinder", size=[.082, .115, .082], mass=.15,
               position=[-.56, .0575, -.16], quaternion=[0, 0, 0, 1])
    return dict(lamp=dict(position=MOUNT, quaternion=[0, 0, 0, 1]), solids=solids, loose=[cup])


def _updated(world, geometry, club):
    if geometry.get("frame", {}).get("anchor") != "centre":
        raise ValueError("Open a kit room with Chrome installed to export measured centre poses.")
    if club:
        # The booth, hand-authored scenery, lamp and original loose props
        # belong to the author. Only replace bodies from a previous kit export.
        parts = geometry.get("kitSolids")
        if not isinstance(parts, list):
            raise ValueError("Update the creator viewer to measure kit pieces in a fork.")
        result = dict(world)
        for group in ("solids", "loose"):
            result[group] = [body for body in world[group] if body.get("generated_by") != "kit"]
    else:
        parts = geometry.get("solids")
        if not parts:
            raise ValueError("Add a floor or counter to the kit room before exporting.")
        result = dict(lamp=world["lamp"], solids=[], loose=[])
        if "reachy-mini" in world:
            result["reachy-mini"] = world["reachy-mini"]
    used = {body["id"] for group in ("solids", "loose") for body in result[group]}
    for part in parts:
        name = part.get("id")
        if not name:
            if "mass" in part:
                raise ValueError("Give every loose part a unique id.")
            stem = re.sub("[^a-z0-9_-]", "-", part["part"].lower())[:50]
            if not stem or not stem[0].isalpha():
                stem = "part"
            name = stem
            suffix = 1
            while name in used:
                suffix += 1
                name = f"{stem}-{suffix}"
        if not isinstance(name, str) or not re.fullmatch("[a-z][a-z0-9_-]{0,63}", name) or name in used:
            raise ValueError(f"Invalid or repeated body id {name}")
        used.add(name)
        # The private MuJoCo adapter accepts two primitives. Bound a mesh or
        # ball by its measured box until mesh colliders are supported.
        shape = "cylinder" if part["shape"] == "cylinder" else "box"
        item = dict(id=name, shape=shape, position=part["position"], size=part["size"], quaternion=part["quaternion"])
        if club:
            item["generated_by"] = "kit"
        if "mass" in part:
            item["mass"] = part["mass"]
        result["loose" if "mass" in part else "solids"].append(item)
    return result


def fork_warnings(folder, render):
    from . import environments
    geometry = render.get("geometry") or {}
    if "kitSolids" not in geometry or folder.name == "dj-club":
        return []
    path = folder / "physics.json"
    if not path.is_file():
        return ["This fork has no physics.json. Kit pieces are visual only."] if geometry["kitSolids"] else []
    world = environments.read(path)
    expected = _updated(world, geometry, True)
    old = {item["id"]: item for group in ("solids", "loose") for item in world[group]}
    new = {item["id"]: item for group in ("solids", "loose") for item in expected[group]}
    stale = sorted(key for key in old.keys() | new.keys() if old.get(key) != new.get(key))
    if not stale:
        return []
    return ["Kit bodies missing, moved or removed: " + ", ".join(stale) +
            ". From the source folder run pai env check . --write-physics."]


def export(folder, render):
    """Save measured centre poses only on the author's explicit request."""
    from . import environments
    if folder.name == "dj-club":
        raise ValueError("Fork FILAMENT before exporting kit pieces.")
    path = folder / "physics.json"
    if path.is_symlink():
        raise ValueError("Expected a regular physics.json")
    world = environments.read(path)
    club = environments.read(folder / "environment.json").get("music") == "club"
    result = _updated(world, render.get("geometry") or {}, club)
    if club and result == world:
        return world
    from .dj_physics import _model
    from .testing import JOINT_NAMES, PRODUCT_REACH
    _model(result, {name: (reach, reach) for name, reach in zip(JOINT_NAMES, PRODUCT_REACH)})
    content = json.dumps(result, indent=2, allow_nan=False) + "\n"
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        staged = Path(tmp) / "physics.json"
        staged.write_text(content, encoding="utf-8")
        staged.replace(path)
    return result
