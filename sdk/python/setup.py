"""The build's one step past pyproject.toml: Mirror's built pages go into the wheel as pai/mirror.

pai robot start serves them, so `pai env open live` shows the simulated lamp in 3D with no repository clone. They come
from ../apps/mirror/dist, built by Mirror's own tools, and are kept out of src/pai: the lamp's bridge
builds src/pai into every lamp, and serves Mirror on its own.
"""

import hashlib
import io
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist

HERE = Path(__file__).resolve().parent
SCENES = HERE / "scenes" if (HERE / "scenes").is_dir() else HERE.parent / "scenes"
MIRROR = HERE / "mirror-dist"
if (HERE.parent / "apps" / "mirror").is_dir() or not MIRROR.is_dir():
    MIRROR = HERE.parent / "apps" / "mirror" / "dist"


def environment_index(target):
    """Pin raw public files to one Git tree. An sdist already contains that index."""
    target.parent.mkdir(parents=True, exist_ok=True)
    root = HERE.parents[1] / "environments"
    index = HERE / "environments.json"
    if (HERE / "PKG-INFO").is_file() and index.is_file():
        shutil.copyfile(index, target)
        return
    revision, entries = "", {}
    if root.is_dir():
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
        # A local edit must never give the wheel a hash missing from the pinned tree.
        tree = subprocess.check_output(["git", "archive", "--format=tar", revision, "environments"], cwd=root.parent)
        with tarfile.open(fileobj=io.BytesIO(tree)) as archive:
            for item in archive:
                parts = Path(item.name).parts
                if not item.isfile() or len(parts) < 3 or any(p.startswith(".") for p in parts):
                    continue
                _, name, *path = parts
                rel = Path(*path)
                if rel.as_posix() not in {"environment.json", "scene.json", "challenge.json", "NOTES.md",
                                        "starter/main.py", "starter/facts.json", "picture.jpg", "physics.json",
                                        "examples/good.py", "examples/weak.py"} and not (
                    path[0] in {"room", "voices"} and rel.suffix.lower() in
                    {".glb", ".gltf", ".bin", ".webp", ".hdr", ".jpg", ".jpeg", ".png", ".json", ".wav", ".mp3", ".ogg"}
                ):
                    continue
                entry = entries.setdefault(name, {"files": {}})
                content = archive.extractfile(item).read()
                entry["files"][rel.as_posix()] = hashlib.sha256(content).hexdigest()
                if path == ["environment.json"]:
                    entry["info"] = json.loads(content)
                    if entry["info"]["name"] != name:
                        raise ValueError(f"Name must match {name}")
                elif path == ["challenge.json"]:
                    practice = json.loads(content)["practice"]
                    entry["scored"] = any(bool(case.get("rubric")) for case in practice)
        for name, entry in entries.items():
            required = {"scene.json", "challenge.json", "picture.jpg", "starter/main.py"}
            if "info" not in entry or not required.issubset(entry["files"]):
                raise ValueError(f"Incomplete environment at {revision}: {name}")
            entry["info"]["scored"] = entry.pop("scored")
    target.write_text(json.dumps({"revision": revision, "entries": entries}, sort_keys=True), encoding="utf-8")


class sdist_with_mirror(sdist):
    """Make the published source self-contained, just like the checkout."""

    def make_release_tree(self, base_dir, files):
        check_release_viewer(self.distribution.get_version())
        super().make_release_tree(base_dir, files)
        environment_index(Path(base_dir) / "environments.json")
        shutil.copytree(SCENES, Path(base_dir) / "scenes")
        shutil.copytree(MIRROR, Path(base_dir) / "mirror-dist", ignore=shutil.ignore_patterns(".*"))


class build_py_with_mirror(build_py):
    def run(self) -> None:
        check_release_viewer(self.distribution.get_version())
        super().run()
        if not (MIRROR / "index.html").is_file():
            raise SystemExit(f"no Mirror build in {MIRROR}: build the wheel from a PhysicalAI checkout")
        # Copied over what is there, so two builds of one checkout at once both finish; then what an
        # older Mirror build left is removed.
        environment_index(Path(self.build_lib) / "pai" / "environments.json")
        scenes = Path(self.build_lib) / "pai" / "scenes"
        scenes.mkdir(parents=True, exist_ok=True)
        for path in SCENES.glob("*.json"):
            shutil.copy2(path, scenes)
        for path in scenes.glob("*.json"):
            if not (SCENES / path.name).exists():
                path.unlink(missing_ok=True)
        target = Path(self.build_lib) / "pai" / "mirror"
        shutil.copytree(MIRROR, target, ignore=shutil.ignore_patterns(".*"), dirs_exist_ok=True)
        kept = {path.relative_to(MIRROR) for path in MIRROR.rglob("*") if not path.name.startswith(".")}
        for path in sorted(target.rglob("*"), reverse=True):
            if path.relative_to(target) not in kept:
                path.unlink() if path.is_file() else path.rmdir()


def check_release_viewer(version):
    # The source distribution was checked before copying mirror-dist. Its wheel
    # build has no viewer source. Keep editable development installs Node-free.
    if ".dev" not in version and MIRROR.name == "dist":
        import runpy
        runpy.run_path(str(MIRROR.parent / "check_build.py"))["check"]()


setup(cmdclass={"build_py": build_py_with_mirror, "sdist": sdist_with_mirror})
