"""The front page in a clean shell, using the installed CLI and library."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


def test_first_program(tmp_path):
    env = dict(os.environ, PAI_HOME=str(tmp_path / "config"), XDG_STATE_HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path))
    env.pop("ROBOT", None)
    env.pop("PYTHONPATH", None)

    def run(*args):
        print(*args, flush=True)
        result = subprocess.run(args, env=env, cwd=tmp_path, text=True, stdout=subprocess.PIPE, timeout=60)
        print(result.stdout, flush=True)
        result.check_returncode()
        return result.stdout.strip()

    try:
        status = json.loads(run("pai", "robot", "start", "lamp", "--json"))
        assert status["address"].startswith("127.0.0.1:")
        assert status["virtual"]
        run("pai", "robot", "use", "lamp")
        run("pai", "say", "Hello, world")
        assert "stand-in answer" in run("pai", "think", "Say good morning")
        assert "stand-in plan" in run("pai", "think", "--slow", "Plan my evening")

        # Exercise the actual examples, including a published npm version when the page pins one.
        guide = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
        examples = guide.split("## Write your first program", 1)[1].split("## ", 1)[0]
        first = tmp_path / "first.py"
        first.write_text(examples.split("```python\n", 1)[1].split("```", 1)[0], encoding="utf-8")
        run(sys.executable, str(first))

        package = re.search(r"(?:^|`)npm install (@autonomous-ai/physical-ai(?:@[0-9a-z.-]+)?)(?=`|$)", examples, re.M)
        assert package
        npm = shutil.which("npm")
        assert npm
        spec = package[1]
        if spec == "@autonomous-ai/physical-ai":
            # Before release, npm latest lacks the API introduced by this checkout.
            js = Path(__file__).resolve().parents[1] / "js"
            assert json.loads((js / "package.json").read_text(encoding="utf-8"))["name"] == spec
            run(npm, "pack", str(js), "--silent")
            archive, = tmp_path.glob("*.tgz")
            spec = str(archive)
        run(npm, "install", "--ignore-scripts", "--no-audit", spec)
        script = tmp_path / "first.mjs"
        script.write_text(examples.split("```js\n", 1)[1].split("```", 1)[0], encoding="utf-8")

        # Check explicit selection too. Network discovery still needs a real robot.
        env["ROBOT"] = status["address"]
        assert "the bridge answers" in run("pai", "robot", "doctor")
        run("node", str(script))

        # The checkout can also find a single simulator with no ROBOT set.
        del env["ROBOT"]
        local = tmp_path / "checkout"
        local.mkdir()
        (local / "package.json").write_text("{}")
        run(npm, "install", "--prefix", str(local), "--ignore-scripts", "--no-audit",
            str(Path(__file__).resolve().parents[1] / "js"))
        run("node", str(shutil.copy(script, local)))
    finally:
        run("pai", "robot", "stop", "lamp")
    assert not json.loads(run("pai", "robot", "info", "lamp", "--json"))["address"]
