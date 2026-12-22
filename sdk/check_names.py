"""Compare the command parser, public SDK operations and generated reference."""
import argparse
import inspect
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "python/src"))
import pai
from pai import cli, skills


def commands(parser, prefix=""):
    groups = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if not groups:
        yield prefix
        if prefix == "think" and "--slow" in parser._option_string_actions:
            yield "think --slow"
    for group in groups:
        for name, child in group.choices.items():
            yield from commands(child, (prefix + " " + name).strip())


def public(obj):
    return {n for n in dir(obj) if not n.startswith("_") and callable(getattr(obj, n))}


def python_names():
    names = {n for n in pai.__all__ if inspect.isfunction(getattr(pai, n))}
    for group in ("robot", "program", "env", "skill"):
        names.update(group + "." + name for name in public(getattr(pai, group)))
    names.update("skills." + n for n in skills.__all__ if n != "skill_files")
    return names


def node_names():
    script = """
    import * as pai from './src/index.js';
    const methods = o => Object.entries(o).filter(([k,v]) => typeof v === 'function' && /^[a-z]/.test(k)).map(([k]) => k);
    const names = methods(pai).map(n => "pai." + n);
    for (const group of ['robot','program','skill','env']) {
      for (const name of methods(pai[group] || {})) names.push('pai.'+group+'.'+name);
    }
    for (const [name, desc] of Object.entries(Object.getOwnPropertyDescriptors(pai.Robot.prototype))) {
      if (name !== 'constructor' && !name.startsWith('_') && typeof desc.value === 'function') names.push('robot.'+name);
    }
    console.log(JSON.stringify(names));
    """
    return set(json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", script], cwd=ROOT / "js", text=True)))


def compare(surface, actual, expected):
    if actual != expected:
        raise SystemExit(f"{surface} differs from sdk/names.json. Unlisted {sorted(actual-expected)}, missing {sorted(expected-actual)}")


def check(data):
    rows = data["operations"]
    for surface in ("cli", "python", "javascript"):
        entries = [row[surface] for row in rows if row[surface]]
        if len(entries) != len(set(entries)):
            raise SystemExit(f"Duplicate {surface} operation in sdk/names.json")
    for row in rows:
        if any(row[k] is None for k in ("cli", "python", "javascript")) and not row["note"]:
            raise SystemExit(f"Explain omitted surfaces in {row}")
        if row["python"] and row["javascript"]:
            py = row["python"].split("(")[0].removeprefix("pai.")
            js = row["javascript"].removeprefix("await ").split("(")[0].split(".", 1)[-1]
            if py != js:
                raise SystemExit(f"SDK names disagree: {py}, {js}")
        if row["cli"] and row["python"] and row["cli"].split()[0] not in ("service", "topic"):
            expected = {"think": "think_fast", "think --slow": "think_slow"}.get(row["cli"], row["cli"].replace(" ", "."))
            if expected != row["python"].split("(")[0].removeprefix("pai."):
                raise SystemExit(f"CLI and Python names disagree: {row}")
    compare("CLI", set(commands(cli._parser())), {r["cli"] for r in rows if r["cli"]})
    py = {r["python"].split("(")[0].removeprefix("pai.") for r in rows if r["python"]}
    legacy = set(data["python_aliases"])
    compare("Python", python_names(), py | legacy)
    compare("Alias targets", set(data["python_aliases"].values()) - py, set())
    js = {r["javascript"].split("(")[0].removeprefix("await ") for r in rows if r["javascript"]}
    shared = {n for n in py if n in ("say", "gesture", "move", "light")}
    js.update("robot." + name for name in shared)
    compare("JavaScript", node_names(), js)
    compare("Python connections", public(pai.Lamp),
            {n.removeprefix("robot.") for n in js if n.startswith("robot.")} |
            {"features", "flush", "think_fast", "think_slow"} | {n for n in legacy if "." not in n})


def render(data):
    lines = ["# CLI and SDK names", "", "<!-- Generated from sdk/names.json by sdk/check_names.py --write -->", "",
             "Use a running robot. A name selects one connection without changing the default. In JavaScript, `robot` is the result of `await pai.connect()`.", "",
             "| CLI | Python | JavaScript | Notes |", "|---|---|---|---|"]
    for row in data["operations"]:
        cells = [("`" + ("pai " if key == "cli" else "") + row[key] + "`") if row[key] else "—"
                 for key in ("cli", "python", "javascript")]
        lines.append("| " + " | ".join(cells + [row["note"]]) + " |")
    lines += ["", "## Migration", "", "Both Python spellings work without warnings. Existing wire topic and service names stay unchanged.", "",
              "| Previous | Current |", "|---|---|"]
    for old, new in data["python_aliases"].items():
        lines.append(f"| `pai.{old}` | `pai.{new}` |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    data = json.loads((ROOT / "names.json").read_text())
    check(data)
    output = ROOT / "reference/commands.md"
    text = render(data)
    if sys.argv[1:] == ["--write"]:
        output.write_text(text)
    elif not output.exists() or output.read_text() != text:
        raise SystemExit("Run python sdk/check_names.py --write and commit the reference.")
    print(f"{len(data['operations'])} operations checked")
