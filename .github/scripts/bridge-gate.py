"""Whether a train needs the bridge gate (the PM, 22 Dec, #12233 c7954072387).

Train 71 changed the updater and no train run moves a stock 21233 lamp, so
the bridge from 21233 broke for three builds before Bench M2 (b) saw it
(#12192 c7950958280, fixed by #12347). A train that changes the updater or a
unit file now waits for Bench M2 (b)'s stock 21233 start on the train's own
build before its merge handoff (`os/docs/joining.md`, "The bridge gate").

    bridge-gate.py --base origin/main [--head HEAD]

prints `bridge gate: needed` and each file that needs it, or `bridge gate:
not needed`. It always exits 0 when git answers: the line is the result.
"""
import argparse
import subprocess
import sys

# The updater: its round, its self-confirmation and the migration, and what
# its binary builds in from elsewhere (every non-test `include_str!` or
# `include_bytes!` in `os/crates/update/src`, Reviewer 1 on #12351): all of
# `os/deploy/` (the product's settings, units, Harness and Hermes files, the
# image's list), the script helper's runtime, and Setup's two pages.
UPDATER = (
    "os/crates/update/",
    "os/deploy/",
    "os/crates/tasks/script-helper/",
    "os/crates/setup/fixtures/serve-own-page.json",
    "os/crates/setup/fixtures/reset-plan-product.json",
)
# Where else the lamp's unit files come from: the image's.
UNIT_ROOTS = ("robots/lamp/",)
UNIT_SUFFIXES = (".service", ".socket", ".timer", ".target", ".path", ".mount", ".slice")


def needs_gate(path):
    """Whether a changed file (repository path) needs the bridge gate."""
    if path.startswith(UPDATER):
        return True
    if not path.startswith(UNIT_ROOTS):
        return False
    name = path.rsplit("/", 1)[-1]
    if name.endswith(UNIT_SUFFIXES):
        return True
    # A drop-in: `<unit>.d/<name>.conf`, and a unit's wants or requires links.
    parent = path.rsplit("/", 2)[-2] if path.count("/") >= 1 else ""
    if parent.endswith(".d") and parent[: -len(".d")].endswith(UNIT_SUFFIXES):
        return True
    return parent.endswith((".wants", ".requires"))


def changed(base, head):
    """Every path the change touches, both sides of a rename."""
    out = subprocess.run(
        ["git", "diff", "--name-status", "-M", f"{base}...{head}"],
        check=True, capture_output=True, text=True,
    ).stdout
    paths = []
    for line in out.splitlines():
        fields = line.split("\t")
        paths.extend(fields[1:])
    return paths


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args(argv)
    hits = sorted({p for p in changed(args.base, args.head) if needs_gate(p)})
    if hits:
        print("bridge gate: needed")
        for path in hits:
            print(f"  {path}")
    else:
        print("bridge gate: not needed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
