#!/usr/bin/env bash
# The SDK release's clean-install smoke (the Mirror PM's order and the laptop lead's HOLD on #12103, 21 Dec).
# sdk-smoke.sh WHAT VERSION [rooms]: installs WHAT (a wheel's path, or physical-ai-sdk==VERSION from PyPI)
# into a new virtual environment from binary wheels only, with an empty home and no environments folder
# named, as an outside developer has; then pip check, pai --help, pai env --help, and pai's version is
# VERSION, and the package carries Mirror's viewer with the editable dj-club. With rooms: pai env ls shows both clubs,
# my-home-gym and shadow-story, --all lists 18, all four open, and a fork of it draws in 3D (Chrome) and passes its check.
set -euo pipefail
what=$1 version=$2 rooms=${3:-}
work=$(mktemp -d)
python3 -m venv "$work/venv"
"$work/venv/bin/python" -m pip install -q --upgrade pip
"$work/venv/bin/python" -m pip install -q --only-binary=:all: "$what"
export PATH="$work/venv/bin:$PATH" HOME="$work/home"
unset PAI_ENVIRONMENTS
mkdir -p "$HOME" "$work/dev"
cd "$work/dev"
python -m pip check
pai --help >/dev/null
for group in env robot program skill topic service; do
  pai "$group" --help >/dev/null
done
pai env fork --help >/dev/null
pai env open live --help >/dev/null
pai robot ls --json >/dev/null
got=$(python -c 'import pai; print(pai.__version__)')
[ "$got" = "$version" ] || { echo "::error::pai is $got, not $version"; exit 1; }
# The wheel carries Mirror's built viewer and the editable dj-club, which a plain source install
# lacks (the Mirror PM's outside-developer check on d0bade6afd): the virtual robot serves them from pai/mirror.
python - <<'PYCHECK'
import pai
from pathlib import Path
from pai import testing
pages = testing.mirror_pages()
inside = Path(pai.__file__).resolve().parent / "mirror"
assert pages is not None and pages.resolve() == inside, f"no viewer in the installed package: {pages}"
for name in ("index.html", "editable-club.json", "mirror-build.json"):
    assert (pages / name).is_file(), f"the installed viewer has no {name}"
print("viewer:", pages)
PYCHECK
echo "installed $got on $(python -V)"
[ "$rooms" = rooms ] || exit 0

# pai env ls shows both clubs, my-home-gym and shadow-story; --all lists all 18, all installed.
pai env ls
pai env ls --json > visible.json
pai env ls --all --json > catalog.json
python - <<'PYCHECK'
import json
from pathlib import Path
visible = [row["name"] for row in json.loads(Path("visible.json").read_bytes())]
catalog = [row["name"] for row in json.loads(Path("catalog.json").read_bytes())]
assert sorted(visible) == ["comedy-club", "dj-club", "my-home-gym", "shadow-story"], f"Unexpected visible environments: {visible}"
assert len(set(catalog)) == 18 and set(visible).issubset(catalog), f"pai env ls --all shows {len(set(catalog))}, not 18: {catalog}"
print("pai env ls:", visible, "--all:", len(catalog))
PYCHECK

for room in comedy-club dj-club my-home-gym shadow-story; do
  timeout 300 pai env open "$room" --no-open
  [ -f "$room/.pai-env.json" ] && [ -f "$room/main.py" ] || { echo "::error::$room did not open a working folder"; exit 1; }
done

# The fork starts from the wheel's editable dj-club; --require-render draws its room in 3D with the
# installed viewer in Chrome, so dj-club's room and the viewer are both proven here.
pai env fork dj-club my-club --directory "$work/dev"
timeout 900 pai env check "$work/dev/my-club" --require-render
echo "smoke passed: both clubs, my-home-gym and shadow-story listed and opened, 18 with --all, the fork rendered"
