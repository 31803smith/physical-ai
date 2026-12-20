"""A renamed setting is still read by its old name (#9961, the rename; #9674, Names).

A program reads its `PAI_` setting first and still reads the old `LAMP_` (or
`LAMPOS_`) name when only that one is set, for one release after customers move.
Rust does it with `pai_env::var` / `pai_env::var_os`; Python and shell name the
old spelling themselves (`os.environ.get("PAI_X", os.environ.get("LAMP_X"))`,
`${PAI_X:-${LAMP_X:-}}`).

On a pull request: a line the change adds may not read a `PAI_` setting that
had an old name (one the base tree still spells anywhere but a recorded capture)
directly, unless its file also names the old spelling outside a comment line. Without --base: every
such read left in the tree.

Not judged: the places old-names.py keeps (tests, fixtures, pai-env itself, the
updater's migration), a Rust file's unit tests, examples and build scripts,
comment lines, the repository's own CI, and a name built at run time.
"""
import argparse
import importlib.util
from pathlib import Path
import re
import subprocess
import sys

spec = importlib.util.spec_from_file_location("old_names", Path(__file__).with_name("old-names.py"))
O = importlib.util.module_from_spec(spec)
spec.loader.exec_module(O)

# A setting the same release both sets and reads: one part hands it to its own
# child, so the reader never meets a value written under the old name.
SAME_RELEASE = {
    "NS_": "pai-tasks hands it to its own namespace wrapper; the updater rewrites an old wrapper's spellings",
    "SIM_BACKGROUND": "`pai sim --background` sets it for its own child",
}
# One file's read whose old spelling belongs to another program.
KNOWN = {
    ("os/tools/virtual-lamp/entrypoint.sh", "RELAY_KEY"):
        "the container's forwarder is handed PAI_RELAY_KEY from the key file and reads no other name; "
        "LAMP_RELAY_KEY is lamp-sim's, and the launcher passes neither into the container",
}
# Recorded captures of old scripts: no release reads them.
NOT_A_RELEASE = ":!os/docs/verification"

NAME = r"PAI_([A-Z0-9][A-Z0-9_]*)"
# Rust: std's reader, by literal or by a constant, the constant perhaps reached by a
# path (`std::env::var(pai_eyes::npu::ENVIRONMENT)`, #11714); `pai_env::var` is the fallback.
RUST = re.compile(r"(?<![A-Za-z0-9_])(?:std::)?env::var(?:_os)?\(\s*(?:\"" + NAME + r"\""
                  r"|((?:[a-z_][a-z0-9_]*::)*)([A-Z][A-Z0-9_]*)\s*\))")
RUST_CONST = re.compile(r"const\s+([A-Z][A-Z0-9_]*)\s*:\s*&(?:'static\s+)?str\s*=\s*\"" + NAME + r"\"")
# Python: a read, not an assignment to os.environ.
PYTHON = re.compile(r"(?:environ\.get|getenv|environ\.pop|environ\.setdefault)\(\s*[\"']" + NAME + r"[\"']"
                    r"|environ\[\s*[\"']" + NAME + r"[\"']\s*\](?!\s*=[^=])")
# Shell and units: an expansion (`$PAI_X`, `${PAI_X…}`, a unit's `$${PAI_X…}`).
SHELL = re.compile(r"\$\{?" + NAME)
COMMENT = re.compile(r"\s*(#|//)")
# A shell variable the file sets for itself (not one put before a command for its child).
OWN = r"(?m)^\s*(?:export\s+|local\s+|readonly\s+|declare\s+-\w+\s+)?PAI_{}=(?:\"[^\"]*\"|'[^']*'|[^\s;&|]*)\s*(?:$|;|&&|\|\||#)"
OLD_SPELLING = re.compile(r"(?<![A-Za-z0-9_])(?:LAMP|LAMPOS)_([A-Z0-9][A-Z0-9_]*)")
NOT_SHELL = (".rs", ".py", ".md", ".json", ".jsonl", ".toml", ".lock", ".yml", ".yaml", ".txt", ".csv")


def judged(path):
    parts = path.split("/")
    return not (O.kept(path) or path.startswith(".github/") or "examples" in parts[:-1]
                or parts[-1] == "build.rs")


def reads(path, line, text):
    """The suffixes of the `PAI_` settings one line reads directly. `text` is
    the whole file, for a Rust constant's value."""
    if COMMENT.match(line):
        return set()
    if path.endswith(".rs"):
        found = set()
        for literal, prefix, const in RUST.findall(line):
            if literal:
                found.add(literal)
            elif const:
                found |= resolve(path, text, prefix, const)
        return found
    if path.endswith(".py"):
        return {a or b for a, b in PYTHON.findall(line)}
    if path.endswith(NOT_SHELL):
        return set()
    return {s for s in SHELL.findall(line) if not re.search(OWN.format(re.escape(s)), text)}


_NAMED = {}
# {constant: [(path, suffix)]} for every Rust `const NAME: &str = "PAI_…"` in the tree; set by main().
CONSTANTS = {}


def constants_at(rev):
    out = subprocess.run(["git", "grep", "-I", "-E", r"const +[A-Z][A-Z0-9_]* *: *&('static +)?str *= *\"PAI_",
                          rev, "--", "*.rs"], capture_output=True).stdout.decode("utf-8", "replace")
    found = {}
    for record in out.splitlines():
        path, text = record[len(rev) + 1:].split(":", 1)
        for name, value in RUST_CONST.findall(text):
            found.setdefault(name, []).append((path, value))
    return found


def crate_of(path):
    """`os/crates/eyes/src/npu.rs` -> `os/crates/eyes/`; None outside a crate's folder."""
    m = re.match(r"(.*?/)src/", path)
    return m[1] if m else None


def resolve(path, text, prefix, const):
    """What a constant read by `prefix::CONST` holds, as the compiler would find it, roughly:
    the reading file's own; else, by the path's last module (`npu::` -> npu.rs or npu/mod.rs)
    and crate (`pai_eyes::` -> os/crates/eyes/, a bare name -> the reading file's crate).
    A name still ambiguous after that is not judged."""
    if not prefix:
        here = {v for n, v in RUST_CONST.findall(text) if n == const}
        if here:
            return here
    segments = [s for s in prefix.split("::") if s and s not in ("crate", "self", "super")]
    crate = crate_of(path)
    if segments and segments[0].startswith("pai_"):
        crate = None
        short = segments.pop(0)[len("pai_"):].replace("_", "-")
        candidates = [(p, v) for p, v in CONSTANTS.get(const, []) if crate_of(p) and crate_of(p).rstrip("/").endswith("/" + short)]
    else:
        candidates = [(p, v) for p, v in CONSTANTS.get(const, []) if crate and p.startswith(crate)]
    if segments:
        last = segments[-1]
        candidates = [(p, v) for p, v in candidates if p.endswith(f"/{last}.rs") or p.endswith(f"/{last}/mod.rs")]
    values = {v for _, v in candidates}
    return values if len(values) == 1 else set()


def spoken(text):
    """The old spellings a file names outside its comment lines."""
    return set(OLD_SPELLING.findall("\n".join(l for l in text.splitlines() if not COMMENT.match(l))))


def missing(path, line, text, renamed, number=0, tests=None):
    """The renamed settings a judged line reads with no fallback in its file."""
    if not judged(path) or (number and path in (tests or {}) and number >= tests[path]):
        return []
    if id(text) not in _NAMED:
        _NAMED[id(text)] = (text, spoken(text))
    named = _NAMED[id(text)][1]
    return sorted(s for s in reads(path, line, text)
                  if s in renamed and s not in named and (path, s) not in KNOWN
                  and not any(s.startswith(k) for k in SAME_RELEASE))


def renamed_at(rev):
    """Every suffix the tree at rev spells with an old prefix."""
    # No `\b` here: git's own ERE may not know it, and it would then match nothing at all.
    # OLD_SPELLING, applied after, keeps the name boundary.
    out = subprocess.run(["git", "grep", "-h", "-o", "-I", "-E", r"(LAMP|LAMPOS)_[A-Z0-9][A-Z0-9_]*", rev,
                          "--", ".", NOT_A_RELEASE],
                         capture_output=True).stdout.decode("utf-8", "replace")
    return {m[1] for m in OLD_SPELLING.finditer(out)}


def show(rev, path):
    return subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True).stdout.decode("utf-8", "replace")


def added(diff):
    """[(path, line number in the new file, text)] for each added line."""
    out = []
    path, header, b = None, False, 0
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            path, header = None, True
        elif header and not line.startswith("@@"):
            if line.startswith("+++ "):
                path = None if line == "+++ /dev/null" else line[4:].removeprefix("b/")
        elif line.startswith("@@"):
            header = False
            b = int(O.HUNK.match(line)[2])
        elif line.startswith("+"):
            if path:
                out.append((path, b, line[1:]))
            b += 1
    return out


def remaining():
    """[(path, line, suffix)] for each direct read of a renamed setting left in the tree."""
    out = O.git("grep", "-I", "-n", "-z", "-E", r"PAI_[A-Z0-9]|env::var")
    tests, renamed, texts, found = O.unit_tests(), renamed_at("HEAD"), {}, []
    for record in out.split("\n"):
        if not record:
            continue
        path, number, line = record.split("\0", 2)
        if not judged(path):
            continue
        if path not in texts:
            texts[path] = Path(path).read_text(errors="replace")
        for s in missing(path, line, texts[path], renamed, int(number), tests):
            found.append((path, int(number), s))
    return found


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="the pull request's base, e.g. origin/main")
    args = ap.parse_args(argv)
    CONSTANTS.update(constants_at("HEAD"))
    if args.base:
        fork = O.git("merge-base", args.base, "HEAD").strip()
        lines = added(O.git("diff", "-M", "--unified=0", "--no-color", "--no-ext-diff", f"{fork}..HEAD"))
        renamed = renamed_at(fork)
        tests, texts, bad = O.unit_tests("HEAD"), {}, 0
        for path, number, line in lines:
            if path not in texts:
                texts[path] = show("HEAD", path)
            for s in missing(path, line, texts[path], renamed, number, tests):
                bad += 1
                print(f"{path}:{number}: reads PAI_{s} directly, and it was LAMP_{s} (or LAMPOS_{s}); "
                      f"read it through pai_env (Rust), or fall back to the old name (Python, shell)")
        if bad:
            return 1
        print("No new read of a renamed setting skips its old name.")
    left = remaining()
    print(f"Reads of a renamed setting that skip its old name: {len(left)}")
    for path, number, s in left:
        print(f"  {path}:{number}: PAI_{s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
