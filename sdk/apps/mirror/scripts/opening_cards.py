"""Render both template cards before packaging. Run with the SDK source on PYTHONPATH."""
import json
import os
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory

from pai import env_check, env_new, env_remix, env_render, env_room, testing


def main():
    pages = testing.mirror_pages()
    if not pages or not (pages / "editable-club.json").is_file():
        raise SystemExit("Build the creator viewer first.")
    root = Path(__file__).resolve().parents[1]
    if pages.resolve() != root / "dist":
        raise SystemExit("Use this checkout's SDK on PYTHONPATH.")
    guard = runpy.run_path(str(root / "check_build.py"))
    guard["check"](root)
    manifest = pages / "mirror-build.json"
    hashes = json.loads(manifest.read_bytes())
    catalog = root.parents[2] / "environments"
    os.environ["PAI_ENVIRONMENTS"] = str(catalog)
    if not catalog.is_absolute() or not (catalog / "dj-club/environment.json").is_file():
        raise SystemExit("Build with the trusted FILAMENT example in environments/dj-club.")
    with TemporaryDirectory() as temp:
        os.environ["XDG_STATE_HOME"] = temp
        for template in ("desk", "fork"):
            folder = Path(temp).resolve() / ("creator-" + template)
            folder.mkdir()
            env_new._write(folder, folder.name, "Local author")
            if template == "fork":
                env_remix.copy_public("dj-club", folder)
            _, cases = env_check._validate(folder)
            render = env_render.check(folder, cases, required=True, picture=True)
            if not render.get("people") or "cup" not in render.get("loose", []):
                raise ValueError(f"{template}: missing guest or loose cup")
            if template == "desk" and env_room.export(folder, render) != env_room.starter_world():
                raise ValueError("Night Desk geometry does not match its initial physics.")
            target = pages / (folder.name + ".jpg")
            target.write_bytes((folder / "picture.jpg").read_bytes())
            hashes["outputs"][target.name] = guard["digest"](target)
            print(target, render["message"], flush=True)
    manifest.write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
    guard["check"](root)


if __name__ == "__main__":
    main()
