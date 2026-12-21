"""Copy only public authoring inputs into a new independent workspace."""
from __future__ import annotations

import json
from pathlib import Path
import shutil

from . import environments as data, testing
from .env_deck import FIRST, SECONDS, SLOTS


def copy_public(name: str, target: Path):
    info, source = data.resolve(name)
    source = source.resolve()
    new = target.name
    metadata = data.read(target / "environment.json")
    if not set(data.robot_kinds(metadata)).issubset(data.robot_kinds(info)):
        raise ValueError("Use the same robot kind as the source.")
    original = name == "dj-club"
    club = original or info.get("music") == "club"
    if not original and data.created(name) != source:
        raise ValueError("Remix dj-club or a local environment created with pai env new.")

    def checked(rel):
        file = source / rel
        if not file.is_relative_to(source) or file.resolve() != file or not file.is_file():
            raise ValueError(f"Missing or unsafe public file {rel} in {name}")
        return file

    def write(rel, value):
        (target / rel).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")

    def copy(rel):
        dest = target / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(checked(rel), dest)

    scene = data.read(checked("scene.json"))
    scene = {key: scene[key] for key in ("scene", "moments", "place") if key in scene}
    scene.update(name=new, title=metadata["title"])
    job = data.read(checked("challenge.json"))
    public = {k: job[k] for k in ("role", "needs", "ideas", "job", "senses", "great", "facts", "kinds",
                                  "practice", "starts", "level") if k in job}
    public.update(id=new, room=new, title=metadata["title"], starter="starter/")
    metadata.update(teaser=info["teaser"], remix_of=name, remix_author=info["author"], remix_version=info["version"])
    if club:
        metadata["music"] = "club"
    if original:
        # A private judge is not part of an author's local practice. Keep
        # the original night and one editable crate, evaluated by local goals.
        # Keep the booth visible while idle. Restore the original request
        # position as soon as practice starts, including any author overrides.
        place = scene["place"]
        opening = {}
        if "request-left" in place["spots"]:
            for person in place["people"]:
                if person["id"] == "nadia" and person["at"] == "request":
                    opening[person["id"]] = person["at"]
                    person["at"] = "request-left"
        for moment in public["practice"]:
            for person, spot in opening.items():
                moment.setdefault("start", {}).setdefault(person, {}).setdefault("at", spot)
            moment.pop("rubric", None)
            if moment.get("facts") == public["facts"]:
                del moment["facts"]
            moment["goals"] = []
            for cue in range(1, SLOTS + 1):
                start = FIRST + (cue - 1) * SECONDS
                # Windows exclude the right endpoint. A command at the start is already late.
                moment["goals"].append({"say": f"Queue track {cue} before {start} s", "topic": "music/play",
                                        "is": {"cue": cue}, "to": start, "windows": [[0, start]], "minimum": 1})
    write("scene.json", scene)
    write("challenge.json", public)
    write("environment.json", metadata)
    for rel in ("picture.jpg", "starter/main.py", "examples/good.py", "examples/weak.py"):
        copy(rel)
    for rel in ("NOTES.md", "starter/facts.json", "physics.json"):
        if (source / rel).is_file():
            copy(rel)
    if original and (target / "NOTES.md").is_file():
        notes = target / "NOTES.md"
        notes.write_text(notes.read_text(encoding="utf-8").replace(
            " The official crowd on the site is stricter and different.", ""), encoding="utf-8")
    for path in (source / "room").glob("*"):
        if not path.name.startswith(".") and path.suffix.lower() in {
                ".glb", ".gltf", ".bin", ".hdr", ".webp", ".jpg", ".jpeg", ".png"}:
            copy(path.relative_to(source))
    for moment in public["practice"]:
        for variant in range(1 + len(moment.get("variants", []))):
            from .sim_files import valid_id
            if not valid_id(moment["name"]):
                raise ValueError("Invalid practice name")
            voices = source / "voices" / moment["name"] / f"v{variant}"
            for path in voices.glob("*"):
                if path.name == "manifest.json" or path.suffix.lower() in {".wav", ".mp3", ".ogg"}:
                    copy(path.relative_to(source))
    if original:
        pages = testing.mirror_pages()
        if not pages or not (pages / "editable-club.json").is_file():
            raise ValueError("Install a creator wheel that includes the editable FILAMENT example.")
        code = data.read(pages / "editable-club.json")
        # Only a first-generation FILAMENT fork uses the shipped camera.
        # Copies of authored clubs keep the author's own picture.
        if (pages / "creator-fork.jpg").is_file():
            shutil.copyfile(pages / "creator-fork.jpg", target / "picture.jpg")
    else:
        code = {"room": checked(f"room/{name}.ts").read_text(encoding="utf-8")}
        if (source / "room" / f"{name}-crowd.ts").exists():
            code["crowd"] = checked(f"room/{name}-crowd.ts").read_text(encoding="utf-8")
    main = code["room"].replace(f"./{name}-crowd", f"./{new}-crowd")
    (target / "room" / f"{new}.ts").write_text(main, encoding="utf-8")
    if "crowd" in code:
        (target / "room" / f"{new}-crowd.ts").write_text(code["crowd"], encoding="utf-8")
